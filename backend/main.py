"""
Main FastAPI application for NLP Order Chatbot
Handles Telegram webhooks, admin endpoints, and service coordination
"""

import os
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from telegram import Update
import uvicorn

from database import init_db
from llm_service import LLMService
from telegram_handler import TelegramHandler
from admin_api import router as admin_router

# Global variables
telegram_handler = None
llm_service = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    global telegram_handler, llm_service
    
    # Startup
    print("Starting NLP Order Chatbot...")
    
    # Initialize database
    try:
        await init_db()
        print("Database initialized successfully")
    except Exception as e:
        print(f"Database initialization failed: {e}")
        raise
    
    # Initialize services
    try:
        llm_service = LLMService()
        print("LLM service initialized")
        
        telegram_token = os.getenv("TELEGRAM_TOKEN")
        if telegram_token:
            telegram_handler = TelegramHandler(telegram_token, llm_service)
            print("Telegram handler initialized")
            
            # Set up webhook automatically if NGROK_URL is set
            ngrok_url = os.getenv("NGROK_URL")
            if ngrok_url:
                webhook_url = f"{ngrok_url}/webhook/telegram"
                try:
                    await telegram_handler.setup_webhook(webhook_url)
                    print(f"Telegram webhook automatically set to: {webhook_url}")
                except Exception as e:
                    print(f"Warning: Failed to set up Telegram webhook automatically: {e}")
            else:
                print("NGROK_URL not set, skipping automatic webhook setup")
        else:
            print("Warning: TELEGRAM_TOKEN not set, webhook will not work")
            
    except Exception as e:
        print(f"Service initialization failed: {e}")
        raise
    
    yield  # Application is running
    
    # Shutdown
    print("Shutting down...")
    if telegram_handler:
        await telegram_handler.remove_webhook()

# Create FastAPI app
app = FastAPI(
    title="NLP Order Chatbot API",
    description="Production chatbot for processing natural language orders via Telegram",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure this for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include admin routes
app.include_router(admin_router)

@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "service": "NLP Order Chatbot",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "admin": "/admin/*",
            "telegram_webhook": "/webhook/telegram",
            "health": "/health",
            "docs": "/docs"
        }
    }

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    status = {
        "status": "healthy",
        "services": {
            "api": "running",
            "database": "unknown",
            "llm_service": "unknown",
            "telegram": "unknown"
        }
    }
    
    # Check database
    try:
        from database import get_raw_connection
        conn = await get_raw_connection()
        await conn.execute("SELECT 1")
        await conn.close()
        status["services"]["database"] = "healthy"
    except Exception:
        status["services"]["database"] = "unhealthy"
        status["status"] = "degraded"
    
    # Check LLM service
    if llm_service:
        status["services"]["llm_service"] = "initialized"
    else:
        status["services"]["llm_service"] = "not_initialized"
        status["status"] = "degraded"
    
    # Check Telegram
    if telegram_handler:
        status["services"]["telegram"] = "initialized"
    else:
        status["services"]["telegram"] = "not_initialized"
        status["status"] = "degraded"
    
    return status

@app.post("/webhook/telegram")
async def telegram_webhook(request: Request):
    """Handle Telegram webhook updates"""
    if not telegram_handler:
        raise HTTPException(status_code=503, detail="Telegram handler not initialized")
    
    try:
        # Get update data from request
        update_data = await request.json()
        print(f"Received webhook update: {update_data}")
        
        update = Update.de_json(update_data, telegram_handler.bot)
        
        # Process the update
        if update.message and update.message.text:
            print(f"Processing message from user {update.message.from_user.id}: {update.message.text}")
            
            # Check if this is a test message (fake chat ID)
            is_test = update.message.chat.id < 100000  # Real Telegram chat IDs are much larger
            
            if is_test:
                # Test mode - don't try to send replies
                result = await telegram_handler.handle_message(update, None, test_mode=True)
                return {"status": "ok", "test_mode": True, "result": result}
            else:
                # Real message - create proper context and send replies
                context = type('Context', (), {'bot': telegram_handler.bot})()
                result = await telegram_handler.handle_message(update, context, test_mode=False)
                return {"status": "ok", "test_mode": False, "result": result}
        else:
            print(f"Ignoring update: {update_data}")
            return {"status": "ignored", "reason": "not a text message"}
            
    except Exception as e:
        print(f"Webhook error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Webhook processing failed: {str(e)}")

@app.post("/admin/setup-webhook")
async def setup_webhook(webhook_data: dict):
    """Setup Telegram webhook (admin endpoint)"""
    if not telegram_handler:
        raise HTTPException(status_code=503, detail="Telegram handler not initialized")
    
    webhook_url = webhook_data.get("webhook_url")
    if not webhook_url:
        raise HTTPException(status_code=400, detail="webhook_url is required")
    
    try:
        await telegram_handler.setup_webhook(webhook_url)
        return {"message": "Webhook setup successful", "webhook_url": webhook_url}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to setup webhook: {str(e)}")

@app.delete("/admin/webhook")
async def remove_webhook():
    """Remove Telegram webhook (admin endpoint)"""
    if not telegram_handler:
        raise HTTPException(status_code=503, detail="Telegram handler not initialized")
    
    try:
        await telegram_handler.remove_webhook()
        return {"message": "Webhook removed successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to remove webhook: {str(e)}")

@app.post("/admin/test-extraction")
async def test_extraction(test_data: dict):
    """Test order extraction (admin/debug endpoint)"""
    if not llm_service:
        raise HTTPException(status_code=503, detail="LLM service not initialized")
    
    text = test_data.get("text")
    if not text:
        raise HTTPException(status_code=400, detail="text is required")
    
    try:
        result = await llm_service.extract_order(text, "test_user")
        validation = await llm_service.validate_extraction(result)
        
        return {
            "extraction": result,
            "validation": validation
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Extraction test failed: {str(e)}")

@app.get("/admin/mcp-status")
async def check_mcp_status():
    """Check MCP tools service status"""
    if not llm_service:
        raise HTTPException(status_code=503, detail="LLM service not initialized")
    
    try:
        # Test MCP connection
        products = await llm_service._get_products()
        
        return {
            "status": "healthy" if products else "degraded",
            "products_available": len(products),
            "mcp_url": llm_service.mcp_url
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "mcp_url": llm_service.mcp_url if llm_service else "unknown"
        }

@app.get("/admin/telegram-status")
async def check_telegram_status():
    """Check Telegram webhook status"""
    if not telegram_handler:
        raise HTTPException(status_code=503, detail="Telegram handler not initialized")
    
    try:
        # Get current webhook info
        webhook_info = await telegram_handler.bot.get_webhook_info()
        
        return {
            "status": "configured" if webhook_info.url else "not_configured",
            "webhook_url": webhook_info.url,
            "has_custom_certificate": webhook_info.has_custom_certificate,
            "pending_update_count": webhook_info.pending_update_count,
            "last_error_date": webhook_info.last_error_date,
            "last_error_message": webhook_info.last_error_message,
            "max_connections": webhook_info.max_connections,
            "allowed_updates": webhook_info.allowed_updates
        }
    except Exception as e:
        return {
            "status": "error",
            "error": str(e)
        }

if __name__ == "__main__":
    # Development server
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=port,
        reload=True,
        log_level="info"
    )