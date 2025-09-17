"""
Telegram Handler for processing user messages
Handles message extraction, order processing, and responses
"""

import json
import time
import asyncio
import re
from typing import Dict, Any, Optional, List
from telegram import Update, Bot
from telegram.ext import Application, MessageHandler, filters, ContextTypes
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, insert, update as sql_update
from models import Customer, Order, Product
from database import get_db
from llm_service import LLMService

class TelegramHandler:
    def __init__(self, token: str, llm_service: LLMService):
        self.token = token
        self.llm_service = llm_service
        self.bot = Bot(token=token)
        
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE, test_mode: bool = False):
        """Process incoming Telegram message"""
        message = update.message
        user_id = str(message.from_user.id)
        text = message.text
        
        print(f"Received message from user {user_id}: {text}")
        
        if not text:
            if not test_mode:
                await message.reply_text("Please send a text message with your order details.")
            return {"error": "No text message"}
        
        if not test_mode and context:
            try:
                await context.bot.send_chat_action(chat_id=message.chat_id, action="typing")
            except Exception as e:
                print(f"Warning: Could not send typing indicator: {e}")
        
        try:
            # Extract order ID
            order_id_match = re.search(r'[Oo]rder\s*[Ii][Dd][:]?\s*([Oo][Rr]\d+)', text)
            if not order_id_match:
                order_id_match = re.search(r'([Oo][Rr]\d+)', text)
            if order_id_match:
                order_id_short = order_id_match.group(1).upper()
                print(f"Extracted order ID: {order_id_short}")
            else:
                order_id_short = f"OR{int(time.time())}"
                print(f"Generated order ID: {order_id_short}")
            
            # Extract order using LLM
            print(f"Processing order extraction for: {text}")
            order_data = await self.llm_service.extract_order(text, user_id)
            print(f"Extraction result: {order_data}")
            
            if not order_data.get("success") or not order_data.get("items"):
                help_message = self.llm_service.generate_help_message()
                if not test_mode:
                    await message.reply_text(help_message)
                return {"error": "Extraction failed", "help": help_message}
            
            # Validate extraction
            validation = await self.llm_service.validate_extraction(order_data)
            print(f"Validation result: {validation}")
            
            if not validation.get("valid", False):
                issues = validation.get("issues", [])
                suggestions = validation.get("suggestions", [])
                response = "I need some clarification:\n\n"
                for i, issue in enumerate(issues):
                    suggestion = suggestions[i] if i < len(suggestions) else ""
                    response += f"• {issue}\n"
                    if suggestion:
                        response += f"  → {suggestion}\n"
                response += f"\nPlease provide the missing information."
                if not test_mode:
                    await message.reply_text(response)
                return {"error": "Validation failed", "issues": issues}
            
            # Calculate total
            total = await self._calculate_total(order_data["items"])
            print(f"Calculated total: R{total}")
            
            if total == 0:
                error_msg = (
                    "Sorry, I couldn't recognize the products you mentioned. "
                    "Please specify from our available items:\n"
                    "•24 bottles (R180)\n• 36 bottles (R220)\n• 20 sprays (R150)\n• 48 bottles (R360)"
                )
                if not test_mode:
                    await message.reply_text(error_msg)
                return {"error": "No valid products", "message": error_msg}
            
            # Save to database  
            async for session in get_db():
                try:
                    full_order_id = await self._save_order(
                        session, order_data, user_id, text, total, order_id_short
                    )
                    
                    order_form = self._generate_order_form(order_data, order_id_short, total)
                    
                    await session.execute(
                        sql_update(Order).where(Order.id == full_order_id).values(
                            formatted_order_form=order_form
                        )
                    )
                    await session.commit()
                    
                    confirmation = f"✅ Order received!\n\n{order_form}\n\n"
                    confirmation += f"Please transfer R{total} to our banking details and send us the reference number."
                    
                    print(f"Order processed successfully: {order_id_short}")
                    
                    if not test_mode:
                        await message.reply_text(confirmation)
                    
                    return {
                        "success": True,
                        "order_id": order_id_short,
                        "total": total,
                        "confirmation": confirmation,
                        "order_form": order_form
                    }
                    
                except Exception as e:
                    await session.rollback()
                    print(f"Database error: {e}")
                    raise e # Re-raise the exception to be caught by the outer block
                    
        except Exception as e:
            print(f"Error processing message: {e}")
            import traceback
            traceback.print_exc()
            
            error_msg = str(e)
            if "already exists" in error_msg and "Order with ID" in error_msg:
                user_message = error_msg
            else:
                user_message = "Sorry, something went wrong processing your order. Please try again or contact support."
            
            if not test_mode:
                try:
                    await message.reply_text(user_message)
                except Exception as send_error:
                    print(f"Warning: Could not send error message: {send_error}")
            return {"error": str(e), "message": user_message}
    def _generate_order_form(self, order_data: Dict[str, Any], order_id: str, total: float) -> str:
        """Generate the formatted order form for admin processing"""
        items_text = ""
        for item in order_data['items']:
            qty = item['qty']
            sku = item['sku']
            # Convert SKU to readable format
            readable_name = self._sku_to_readable(sku)
            if items_text:
                items_text += ", "
            items_text += f"{qty}x {readable_name}"
        
        locker = order_data.get('locker', {})
        
        return f"""Most simple order form for team SA 
*Order form*
Names: {order_data['customer_name']}
Order (ID): {order_id}
Stock to collect: {items_text}
Cell nr: {order_data.get('phone', 'Not provided')}
*Pudo Locker name:* {locker.get('name', 'Not specified')}
*Your suburb:* {locker.get('suburb', 'Not specified')}
{locker.get('province', 'Not specified')}
Total: R{total}"""
    
    def _sku_to_readable(self, sku: str) -> str:
        """Convert SKU to readable product name"""
        sku_map = {
            "24-bottles": "24 bottles",
            "36-bottles": "36 bottles", 
            "20-sprays": "20 sprays",
            "24-bottles-20-sprays": "24 bottles + 20 sprays",
            "48-bottles": "48 bottles"
        }
        return sku_map.get(sku, sku.replace("-", " "))
    
    async def _calculate_total(self, items: List[Dict[str, Any]]) -> float:
        """Calculate total price for order items"""
        total = 0.0
        
        async for session in get_db():
            try:
                for item in items:
                    result = await session.execute(
                        select(Product.price).where(Product.sku == item["sku"])
                    )
                    product = result.scalar_one_or_none()
                    if product:
                        total += float(product) * item["qty"]
                break
            except Exception as e:
                print(f"Error calculating total: {e}")
                break
                
        return total
    
    async def _save_order(
        self, 
        session: AsyncSession, 
        order_data: Dict[str, Any], 
        user_id: str, 
        raw_text: str, 
        total: float, 
        order_id_short: str
    ) -> str:
        """Save order to database"""
        
        # Upsert customer
        customer_stmt = select(Customer).where(Customer.telegram_user_id == user_id)
        result = await session.execute(customer_stmt)
        customer = result.scalar_one_or_none()
        
        if customer:
            # Update existing customer
            await session.execute(
                sql_update(Customer).where(Customer.telegram_user_id == user_id).values(
                    name=order_data["customer_name"],
                    phone=order_data.get("phone")
                )
            )
            customer_id = customer.id
        else:
            # Create new customer
            customer_insert = insert(Customer).values(
                telegram_user_id=user_id,
                name=order_data["customer_name"],
                phone=order_data.get("phone")
            )
            
            result = await session.execute(customer_insert)
            await session.commit()
            
            # Get the customer ID by querying again
            customer_stmt = select(Customer).where(Customer.telegram_user_id == user_id)
            result = await session.execute(customer_stmt)
            customer = result.scalar_one_or_none()
            customer_id = customer.id
        
        # Check if order with this ID already exists
        order_check_stmt = select(Order).where(Order.order_display_id == order_id_short)
        result = await session.execute(order_check_stmt)
        existing_order = result.scalar_one_or_none()
        
        if existing_order:
            # Order already exists, raise a specific exception
            raise Exception(f"Order with ID {order_id_short} already exists. Please use a different order ID or check the status of your existing order.")
        
        # Create order
        locker = order_data.get("locker", {})
        locker_address = f"{locker.get('suburb', 'TBD')}, {locker.get('province', 'TBD')}"
        
        order_insert = insert(Order).values(
            customer_id=customer_id,
            order_display_id=order_id_short,
            customer_name=order_data["customer_name"],
            phone=order_data.get("phone"),
            items_text=json.dumps(order_data["items"]),
            locker_name=locker.get("name", "TBD"),
            locker_address=locker_address,
            total_amount=total,
            payment_reference=order_data.get("bank_reference"),  # Store bank reference if extracted
            raw_telegram_message={
                "text": raw_text, 
                "user_id": user_id,
                "source": order_data.get("source", "unknown")
            },
            confidence_score=order_data.get("confidence", 0.0)
        ).returning(Order.id)
        
        result = await session.execute(order_insert)
        order_id = result.scalar_one()
        
        await session.commit()
        return order_id
    
    async def setup_webhook(self, webhook_url: str):
        """Set up Telegram webhook"""
        try:
            await self.bot.set_webhook(url=webhook_url)
            print(f"Webhook set to: {webhook_url}")
        except Exception as e:
            print(f"Failed to set webhook: {e}")
            
    async def remove_webhook(self):
        """Remove Telegram webhook"""
        try:
            await self.bot.delete_webhook()
            print("Webhook removed")
        except Exception as e:
            print(f"Failed to remove webhook: {e}")
    
    def create_application(self) -> Application:
        """Create Telegram application for polling mode"""
        application = Application.builder().token(self.token).build()
        
        # Add message handler
        message_handler = MessageHandler(
            filters.TEXT & ~filters.COMMAND, 
            self.handle_message
        )
        application.add_handler(message_handler)
        
        return application