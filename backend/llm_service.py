"""
LLM Service with Gemini integration and MCP fallback
Handles order extraction from natural language messages
"""

import os
import json
import httpx
import asyncio
from typing import Dict, Any, Optional, List
import google.generativeai as genai
from models import OrderExtraction, OrderItem, LockerInfo

class LLMService:
    def __init__(self):
        # Configure Gemini
        api_key = os.getenv("GEMINI_API_KEY")
        if api_key:
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel("gemini-1.5-pro")
        else:
            self.model = None
            print("Warning: GEMINI_API_KEY not set, using fallback only")
        
        # MCP tools service URL
        self.mcp_url = os.getenv("MCP_TOOLS_URL", "http://localhost:8080")
    
    async def extract_order(self, text: str, user_id: str) -> Dict[str, Any]:
        """Extract order with Gemini + MCP fallback"""
        
        # Get current products from MCP tools
        products = await self._get_products()
        
        # Try Gemini first if available
        if self.model:
            try:
                result = await self._extract_with_gemini(text, products)
                if result.get("confidence", 0) > 0.5:
                    return result
            except Exception as e:
                print(f"Gemini extraction failed: {e}")
        
        # Fallback to MCP tools
        print("Using MCP tools fallback for order extraction")
        return await self._extract_with_mcp(text)
    
    async def _get_products(self) -> List[Dict[str, Any]]:
        """Get products from MCP tools service"""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.mcp_url}/tools/get_products",
                    json={},
                    timeout=10.0
                )
                if response.status_code == 200:
                    data = response.json()
                    return data.get("products", [])
                else:
                    print(f"Failed to get products: {response.status_code}")
                    return []
        except Exception as e:
            print(f"Error getting products: {e}")
            return []
    
    async def _extract_with_gemini(self, text: str, products: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Extract order using Gemini"""
        
        # Build product information for prompt
        products_info = []
        for p in products:
            aliases_str = ", ".join(p.get("aliases", []))
            products_info.append(f"- {p['name']}: R{p['price']} (SKU: {p['sku']}) - Aliases: {aliases_str}")
        
        products_text = "\n".join(products_info) if products_info else """
- 24 Bottles Case: R180 (SKU: 24-bottles) - Aliases: 1 case, 24 bottles, case
- 36 Bottles: R220 (SKU: 36-bottles) - Aliases: 36 bottles  
- 24 Bottles + 20 Sprays: R180 (SKU: 24-bottles-20-sprays) - Aliases: 24 bottles plus 20 sprays
- 20 Spray Bottles: R150 (SKU: 20-sprays) - Aliases: 20 sprays, 20 spray bottles
- 48 Bottles: R360 (SKU: 48-bottles) - Aliases: 48 bottles, 2 cases"""

        prompt = f"""
Extract order details from this customer message: "{text}"

Available products with prices:
{products_text}

Extract these fields:
- customer_name: Full name of the person placing the order
- phone: Phone number (in standard South African format)
- bank_reference: Bank payment reference if provided (e.g., "bank ref :fnb1234")
- items: Array of {{sku, qty}} matching products above
- locker: {{name, suburb, province}} for Pudo locker location

Rules:
1. Match product aliases to the correct SKU
2. Extract customer name from patterns like "I'm [Name]", "Hi, [Name] here", or just "[Name]"
3. Extract phone numbers in formats: 0XXXXXXXXX, +27XXXXXXXXX, or XXXXXXXXXX
4. Extract bank reference if provided in formats like "bank ref :value", "bank reference: value"
5. Identify Pudo locker locations (malls, stores, etc.)
6. Identify suburb and province from the address

Example input: "Hi, John Smith here, I want 1 case, phone 0821234567, bank ref :fnb1234, Pick n Pay Rosebank, Johannesburg, Gauteng"
Example output: {{
  "customer_name": "John Smith",
  "phone": "0821234567",
  "bank_reference": "fnb1234",
  "items": [{{"sku": "24-bottles", "qty": 1}}],
  "locker": {{"name": "Pick n Pay Rosebank", "suburb": "Johannesburg", "province": "Gauteng"}},
  "confidence": 0.9
}}

Return ONLY valid JSON, no other text. Set confidence between 0.0-1.0 based on clarity of extraction.
"""
        
        try:
            response = await asyncio.to_thread(self.model.generate_content, prompt)
            
            # Clean response text
            response_text = response.text.strip()
            if response_text.startswith('```json'):
                response_text = response_text[7:]
            if response_text.endswith('```'):
                response_text = response_text[:-3]
            
            result = json.loads(response_text.strip())
            result["success"] = True
            result["source"] = "gemini"
            return result
            
        except json.JSONDecodeError as e:
            print(f"Gemini JSON decode error: {e}")
            print(f"Response text: {response.text}")
            raise Exception("Invalid JSON from Gemini")
        except Exception as e:
            print(f"Gemini error: {e}")
            raise e
    
    async def _extract_with_mcp(self, text: str) -> Dict[str, Any]:
        """Extract order using MCP tools fallback"""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.mcp_url}/tools/extract_order",
                    json={"text": text},
                    timeout=10.0
                )
                
                if response.status_code == 200:
                    result = response.json()
                    result["source"] = "mcp_fallback"
                    return result
                else:
                    print(f"MCP extraction failed: {response.status_code}")
                    return self._emergency_fallback(text)
                    
        except Exception as e:
            print(f"MCP extraction error: {e}")
            return self._emergency_fallback(text)
    
    def _emergency_fallback(self, text: str) -> Dict[str, Any]:
        """Emergency fallback when all other methods fail"""
        return {
            "customer_name": "Unknown Customer",
            "phone": None,
            "items": [],
            "locker": {
                "name": "Please specify",
                "suburb": "Please specify",
                "province": "Please specify"
            },
            "confidence": 0.1,
            "success": False,
            "source": "emergency_fallback",
            "error": "All extraction methods failed"
        }
    
    async def validate_extraction(self, order_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate extracted order data using MCP tools"""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.mcp_url}/tools/validate_order",
                    json={"order_data": order_data},
                    timeout=10.0
                )
                
                if response.status_code == 200:
                    return response.json()
                else:
                    return {"valid": False, "issues": ["Validation service unavailable"]}
                    
        except Exception as e:
            print(f"Validation error: {e}")
            return {"valid": False, "issues": [f"Validation error: {str(e)}"]}
    
    def generate_help_message(self) -> str:
        """Generate help message for users"""
        return """I couldn't understand your order. Please include:

• Your full name
• Items you want (examples: "1 case", "24 bottles", "36 bottles", "20 sprays", "48 bottles")
• Your phone number
• Pudo locker location (mall or store name, suburb, province)

Example: "Hi, John Smith here, I want 1 case, phone 0821234567, Pick n Pay Rosebank, Johannesburg, Gauteng"

Available products:
• 24 bottles - R180
• 36 bottles - R220  
• 24 bottles plus 20 sprays - R180
• 20 sprays - R150
• 48 bottles - R360"""