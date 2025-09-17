"""
MCP Server for Order Extraction Tools
Provides reliable fallback order extraction using regex and pattern matching
"""

from mcp import Server
import json
import re
import asyncio
import asyncpg
import os
from typing import Dict, List, Any, Optional

class SimpleOrderMCP:
    def __init__(self):
        self.server = Server("simple-order-tools")
        self.db_url = os.getenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/orders")
        self.setup_tools()
    
    def setup_tools(self):
        """Register all MCP tools"""
        
        @self.server.call_tool()
        async def get_products(arguments: dict) -> dict:
            """Get current product list with prices and aliases"""
            try:
                conn = await asyncpg.connect(self.db_url)
                try:
                    skus = arguments.get('skus', [])
                    if skus:
                        query = "SELECT * FROM products WHERE sku = ANY($1)"
                        products = await conn.fetch(query, skus)
                    else:
                        query = "SELECT * FROM products ORDER BY sku"
                        products = await conn.fetch(query)
                    
                    result = []
                    for p in products:
                        result.append({
                            "sku": p["sku"],
                            "name": p["name"], 
                            "price": float(p["price"]),
                            "aliases": p["aliases"] or []
                        })
                    
                    return {"products": result, "success": True}
                finally:
                    await conn.close()
            except Exception as e:
                return {"products": [], "success": False, "error": str(e)}
        
        @self.server.call_tool()
        async def extract_order_simple(arguments: dict) -> dict:
            """Simple regex-based order extraction for fallback"""
            text = arguments["text"]
            
            try:
                # Map common phrases to SKUs
                items = []
                text_lower = text.lower()
                
                # Product matching with aliases
                if any(phrase in text_lower for phrase in ['1 case', '24 bottles', 'case', 'one case']):
                    items.append({"sku": "24-bottles", "qty": 1})
                
                if '36 bottles' in text_lower:
                    items.append({"sku": "36-bottles", "qty": 1})
                
                if any(phrase in text_lower for phrase in ['20 sprays', '20 spray']):
                    items.append({"sku": "20-sprays", "qty": 1})
                
                if any(phrase in text_lower for phrase in ['24 bottles plus 20 sprays', '24 bottles + 20 sprays', '24 bottles and 20 sprays']):
                    # Clear previous items and add combo
                    items = [{"sku": "24-bottles-20-sprays", "qty": 1}]
                
                if any(phrase in text_lower for phrase in ['48 bottles', '2 cases', 'two cases']):
                    items.append({"sku": "48-bottles", "qty": 1})
                
                # Extract customer name (look for capitalized words)
                name_patterns = [
                    r"I'm\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)",
                    r"name\s+is\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)",
                    r"([A-Z][a-z]+\s+[A-Z][a-z]+)(?:\s|,|\.|\s+here)",
                    r"^([A-Z][a-z]+\s+[A-Z][a-z]+)",
                ]
                
                name = "Unknown Customer"
                for pattern in name_patterns:
                    match = re.search(pattern, text)
                    if match:
                        name = match.group(1).strip()
                        break
                
                # Extract phone (SA format)
                phone_patterns = [
                    r'(\+?27\d{9})',
                    r'(0\d{9})',
                    r'(\d{10})',
                ]
                
                phone = None
                clean_text = re.sub(r'\s+', '', text)
                for pattern in phone_patterns:
                    match = re.search(pattern, clean_text)
                    if match:
                        phone = match.group(1)
                        break
                
                # Extract bank reference
                bank_ref = None
                bank_ref_patterns = [
                    r'bank\s*ref\s*:\s*([a-zA-Z0-9]+)',
                    r'bank reference\s*:\s*([a-zA-Z0-9]+)',
                    r'payment ref\s*:\s*([a-zA-Z0-9]+)',
                    r'payment reference\s*:\s*([a-zA-Z0-9]+)',
                ]
                
                for pattern in bank_ref_patterns:
                    match = re.search(pattern, text, re.IGNORECASE)
                    if match:
                        bank_ref = match.group(1).strip()
                        break
                
                # Extract location information
                locker_name = "Not specified"
                suburb = "Not specified" 
                province = "Not specified"
                
                # Common South African locations and malls
                location_patterns = [
                    r'([\w\s]*(?:mall|shopping|centre|center|pick n pay|checkers|woolworths|spar)[\w\s]*)',
                    r'collect\s+at\s+([\w\s]+?)(?:,|\.|$)',
                    r'locker\s+(?:at\s+)?([\w\s]+?)(?:,|\.|$)',
                ]
                
                for pattern in location_patterns:
                    matches = re.findall(pattern, text, re.IGNORECASE)
                    if matches:
                        locker_name = matches[0].strip()
                        break
                
                # Extract suburb and province
                location_segments = re.split(r'[,\.]\s*', text)
                
                # Look for common SA provinces
                provinces = [
                    "gauteng", "western cape", "eastern cape", "kwazulu-natal", 
                    "northern cape", "free state", "limpopo", "mpumalanga", "north west"
                ]
                
                for segment in location_segments:
                    segment_lower = segment.lower().strip()
                    for prov in provinces:
                        if prov in segment_lower:
                            province = prov.title()
                            break
                    
                    # Check for common cities
                    cities = {
                        'johannesburg': 'Gauteng', 'pretoria': 'Gauteng', 'sandton': 'Gauteng',
                        'cape town': 'Western Cape', 'stellenbosch': 'Western Cape',
                        'durban': 'KwaZulu-Natal', 'pietermaritzburg': 'KwaZulu-Natal',
                        'port elizabeth': 'Eastern Cape', 'east london': 'Eastern Cape',
                        'bloemfontein': 'Free State',
                    }
                    
                    for city, prov in cities.items():
                        if city in segment_lower:
                            province = prov
                            suburb = segment.strip()
                            break
                
                # Determine confidence based on extracted information
                confidence = 0.2
                if items:
                    confidence += 0.3
                if phone:
                    confidence += 0.2
                if name != "Unknown Customer":
                    confidence += 0.2
                if locker_name != "Not specified":
                    confidence += 0.1
                
                return {
                    "customer_name": name,
                    "phone": phone,
                    "bank_reference": bank_ref,  # Add bank reference to extracted data
                    "items": items,
                    "locker": {
                        "name": locker_name,
                        "suburb": suburb,
                        "province": province
                    },
                    "confidence": min(confidence, 1.0),
                    "success": True
                }
                
            except Exception as e:
                return {
                    "customer_name": "Unknown",
                    "phone": None,
                    "bank_reference": None,  # Add bank reference to error case
                    "items": [],
                    "locker": {"name": "TBD", "suburb": "TBD", "province": "TBD"},
                    "confidence": 0.0,
                    "success": False,
                    "error": str(e)
                }
        
        @self.server.call_tool()
        async def validate_order_data(arguments: dict) -> dict:
            """Validate extracted order data and suggest improvements"""
            order_data = arguments.get("order_data", {})
            
            issues = []
            suggestions = []
            
            # Check required fields
            if not order_data.get("customer_name") or order_data["customer_name"] == "Unknown Customer":
                issues.append("Customer name not clearly identified")
                suggestions.append("Ask customer to provide their full name")
            
            if not order_data.get("phone"):
                issues.append("Phone number missing")
                suggestions.append("Request customer's phone number")
            
            if not order_data.get("items") or len(order_data["items"]) == 0:
                issues.append("No products identified")
                suggestions.append("Ask customer to specify which products they want")
            
            locker = order_data.get("locker", {})
            if locker.get("name") == "Not specified":
                issues.append("Pickup location not specified")
                suggestions.append("Ask for Pudo locker location")
            
            confidence = order_data.get("confidence", 0.0)
            if confidence < 0.5:
                issues.append("Low confidence in order extraction")
                suggestions.append("Ask customer to clarify their order details")
            
            return {
                "valid": len(issues) == 0,
                "issues": issues,
                "suggestions": suggestions,
                "confidence": confidence
            }
    
    async def start_server(self, host: str = "0.0.0.0", port: int = 8080):
        """Start the MCP server"""
        import uvicorn
        from fastapi import FastAPI
        from mcp.server.fastapi import MCPServer
        
        app = FastAPI(title="Order Extraction MCP Server")
        mcp_app = MCPServer(self.server)
        app.mount("/mcp", mcp_app)
        
        @app.get("/health")
        async def health_check():
            return {"status": "healthy", "service": "order-extraction-mcp"}
        
        config = uvicorn.Config(
            app=app,
            host=host,
            port=port,
            log_level="info"
        )
        server = uvicorn.Server(config)
        await server.serve()

if __name__ == "__main__":
    mcp_service = SimpleOrderMCP()
    asyncio.run(mcp_service.start_server())