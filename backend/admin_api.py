"""
Admin API endpoints for order management
Provides endpoints for payment verification, waybill tracking, and order status updates
"""

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, desc
from typing import List
from datetime import datetime
from models import Order, PaymentVerification, WaybillUpdate, OrderResponse
from database import get_db
import json
import os
import httpx

router = APIRouter(prefix="/admin", tags=["admin"])

# Telegram notification helper
async def send_telegram_notification(chat_id: str, message: str):
    """Send notification to customer via Telegram"""
    try:
        telegram_token = os.getenv("TELEGRAM_TOKEN")
        if not telegram_token:
            print("Warning: TELEGRAM_TOKEN not set, skipping notification")
            return False
            
        url = f"https://api.telegram.org/bot{telegram_token}/sendMessage"
        data = {
            "chat_id": chat_id,
            "text": message,
            "parse_mode": "Markdown"
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=data, timeout=10.0)
            if response.status_code == 200:
                print(f"Notification sent to {chat_id}: {message[:50]}...")
                return True
            else:
                print(f"Failed to send notification: {response.status_code} - {response.text}")
                return False
                
    except Exception as e:
        print(f"Error sending Telegram notification: {e}")
        return False

@router.get("/orders", response_model=List[OrderResponse])
async def get_orders(session: AsyncSession = Depends(get_db)):
    """Get all orders for admin dashboard"""
    try:
        stmt = select(Order).order_by(desc(Order.created_at))
        result = await session.execute(stmt)
        orders = result.scalars().all()
        
        order_responses = []
        for order in orders:
            order_responses.append(OrderResponse(
                id=str(order.id),
                order_display_id=order.order_display_id,
                customer_name=order.customer_name,
                phone=order.phone,
                status=order.status,
                items_text=order.items_text,
                locker_name=order.locker_name,
                locker_address=order.locker_address,
                total_amount=float(order.total_amount),
                payment_reference=order.payment_reference,
                payment_verified=order.payment_verified,
                waybill_number=order.waybill_number,
                formatted_order_form=order.formatted_order_form,
                created_at=order.created_at,
                updated_at=order.updated_at
            ))
        
        return order_responses
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch orders: {str(e)}")

@router.post("/orders/{order_id}/verify-payment")
async def verify_payment(
    order_id: str, 
    payment: PaymentVerification,
    session: AsyncSession = Depends(get_db)
):
    """Admin verifies payment and updates status"""
    try:
        # Check if order exists
        stmt = select(Order).where(Order.id == order_id)
        result = await session.execute(stmt)
        order = result.scalar_one_or_none()
        
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        # Use provided payment reference or existing one if available
        payment_reference = payment.payment_reference.strip() if payment.payment_reference else order.payment_reference
        
        # Validate payment reference
        if not payment_reference or not payment_reference.strip():
            raise HTTPException(status_code=400, detail="Payment reference is required")
        
        # Update order with payment verification
        update_stmt = update(Order).where(Order.id == order_id).values(
            payment_reference=payment_reference,
            payment_verified=True,
            status="paid",
            payment_verified_at=datetime.utcnow(),
            payment_verified_by="admin",
            updated_at=datetime.utcnow()
        )
        
        result = await session.execute(update_stmt)
        await session.commit()
        
        # Check if any rows were affected
        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Order not found or no changes made")
        
        # Send notification to customer
        try:
            if order.raw_telegram_message:
                telegram_data = order.raw_telegram_message
                if isinstance(telegram_data, str):
                    telegram_data = json.loads(telegram_data)
                
                chat_id = telegram_data.get('user_id')
                if chat_id:
                    notification_message = f"""👍 *Payment Verified!*

Your payment for Order {order.order_display_id} has been verified.
💰 Payment Reference: {payment_reference}
📦 Your order is now being prepared for delivery.

We'll notify you once it's ready for pickup at {order.locker_name}.

Thank you for your order! 🙏"""
                    
                    await send_telegram_notification(chat_id, notification_message)
        except Exception as e:
            print(f"Failed to send payment verification notification: {e}")
            # Don't fail the whole operation if notification fails
        
        return {
            "message": "Payment verified successfully", 
            "status": "paid",
            "order_id": order_id,
            "payment_reference": payment_reference
        }
        
    except HTTPException:
        raise
    except Exception as e:
        await session.rollback()
        # Log the actual error for debugging
        print(f"Payment verification error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to verify payment: {str(e)}")

@router.post("/orders/{order_id}/waybill")  
async def add_waybill(
    order_id: str, 
    waybill: WaybillUpdate,
    session: AsyncSession = Depends(get_db)
):
    """Admin adds waybill for Pudo drop-off"""
    try:
        # Check if order exists and payment is verified
        stmt = select(Order).where(Order.id == order_id)
        result = await session.execute(stmt)
        order = result.scalar_one_or_none()
        
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        if not order.payment_verified:
            raise HTTPException(status_code=400, detail="Payment must be verified before adding waybill")
        
        # Update order with waybill
        update_stmt = update(Order).where(Order.id == order_id).values(
            waybill_number=waybill.waybill_number,
            status="packed",
            waybill_added_at=datetime.utcnow(),
            waybill_added_by="admin",
            updated_at=datetime.utcnow()
        )
        
        await session.execute(update_stmt)
        await session.commit()
        
        # Send notification to customer
        try:
            if order.raw_telegram_message:
                telegram_data = order.raw_telegram_message
                if isinstance(telegram_data, str):
                    telegram_data = json.loads(telegram_data)
                
                chat_id = telegram_data.get('user_id')
                if chat_id:
                    notification_message = f"""📦 *Order Shipped!*

Great news! Your order {order.order_display_id} has been shipped.

📝 **Waybill Number:** {waybill.waybill_number}
📍 **Pickup Location:** {order.locker_name}
📍 **Address:** {order.locker_address}

Your order will be available for pickup within 1-2 business days. You'll receive a pickup notification from Pudo.

Please bring ID when collecting your order! 🆔"""
                    
                    await send_telegram_notification(chat_id, notification_message)
        except Exception as e:
            print(f"Failed to send waybill notification: {e}")
        
        return {
            "message": "Waybill added successfully", 
            "status": "packed",
            "order_id": order_id,
            "waybill_number": waybill.waybill_number
        }
        
    except HTTPException:
        raise
    except Exception as e:
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to add waybill: {str(e)}")

@router.post("/orders/{order_id}/mark-delivered")
async def mark_delivered(order_id: str, session: AsyncSession = Depends(get_db)):
    """Mark order as delivered after Pudo drop-off"""
    try:
        # Check if order exists and has waybill
        stmt = select(Order).where(Order.id == order_id)
        result = await session.execute(stmt)
        order = result.scalar_one_or_none()
        
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        if not order.waybill_number:
            raise HTTPException(status_code=400, detail="Waybill must be added before marking as delivered")
        
        # Update order status to delivered
        update_stmt = update(Order).where(Order.id == order_id).values(
            status="delivered",
            pudo_drop_date=datetime.utcnow().date(),
            updated_at=datetime.utcnow()
        )
        
        await session.execute(update_stmt)
        await session.commit()
        
        # Send notification to customer
        try:
            if order.raw_telegram_message:
                telegram_data = order.raw_telegram_message
                if isinstance(telegram_data, str):
                    telegram_data = json.loads(telegram_data)
                
                chat_id = telegram_data.get('user_id')
                if chat_id:
                    notification_message = f"""🎉 *Order Delivered!*

Your order {order.order_display_id} has been successfully delivered!

📦 **Waybill:** {order.waybill_number}
🏪 **Location:** {order.locker_name}
📍 **Address:** {order.locker_address}

Your order is now ready for pickup. Please collect it at your earliest convenience.

Thank you for choosing our service! 🙏

If you have any questions, feel free to contact us."""
                    
                    await send_telegram_notification(chat_id, notification_message)
        except Exception as e:
            print(f"Failed to send delivery notification: {e}")
        
        return {
            "message": "Order marked as delivered",
            "status": "delivered", 
            "order_id": order_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        await session.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to mark order as delivered: {str(e)}")

@router.get("/orders/{order_id}")
async def get_order(order_id: str, session: AsyncSession = Depends(get_db)):
    """Get specific order details"""
    try:
        stmt = select(Order).where(Order.id == order_id)
        result = await session.execute(stmt)
        order = result.scalar_one_or_none()
        
        if not order:
            raise HTTPException(status_code=404, detail="Order not found")
        
        return OrderResponse(
            id=str(order.id),
            order_display_id=order.order_display_id,
            customer_name=order.customer_name,
            phone=order.phone,
            status=order.status,
            items_text=order.items_text,
            locker_name=order.locker_name,
            locker_address=order.locker_address,
            total_amount=float(order.total_amount),
            payment_reference=order.payment_reference,
            payment_verified=order.payment_verified,
            waybill_number=order.waybill_number,
            formatted_order_form=order.formatted_order_form,
            created_at=order.created_at,
            updated_at=order.updated_at
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch order: {str(e)}")

@router.get("/dashboard/stats")
async def get_dashboard_stats(session: AsyncSession = Depends(get_db)):
    """Get dashboard statistics"""
    try:
        # Get order counts by status
        pending_stmt = select(Order).where(Order.status == "pending")
        paid_stmt = select(Order).where(Order.status == "paid")
        packed_stmt = select(Order).where(Order.status == "packed")
        delivered_stmt = select(Order).where(Order.status == "delivered")
        
        pending_result = await session.execute(pending_stmt)
        paid_result = await session.execute(paid_stmt)
        packed_result = await session.execute(packed_stmt)
        delivered_result = await session.execute(delivered_stmt)
        
        pending_count = len(pending_result.scalars().all())
        paid_count = len(paid_result.scalars().all())
        packed_count = len(packed_result.scalars().all())
        delivered_count = len(delivered_result.scalars().all())
        
        # Calculate total revenue (paid orders)
        revenue_stmt = select(Order.total_amount).where(Order.payment_verified == True)
        revenue_result = await session.execute(revenue_stmt)
        revenue_amounts = revenue_result.scalars().all()
        total_revenue = sum(float(amount) for amount in revenue_amounts)
        
        return {
            "orders_by_status": {
                "pending": pending_count,
                "paid": paid_count,
                "packed": packed_count,
                "delivered": delivered_count
            },
            "total_orders": pending_count + paid_count + packed_count + delivered_count,
            "total_revenue": total_revenue
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch dashboard stats: {str(e)}")

@router.get("/products")
async def get_products(session: AsyncSession = Depends(get_db)):
    """Get all available products for reference"""
    try:
        from models import Product
        stmt = select(Product).order_by(Product.sku)
        result = await session.execute(stmt)
        products = result.scalars().all()
        
        return [
            {
                "sku": product.sku,
                "name": product.name,
                "price": float(product.price),
                "aliases": product.aliases or []
            }
            for product in products
        ]
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch products: {str(e)}")