-- NLP Order Chatbot Database Schema
-- Production-ready schema with all required tables

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Customers table
CREATE TABLE customers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    phone VARCHAR(20),
    telegram_user_id VARCHAR(50) UNIQUE,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Products table with aliases for natural language matching
CREATE TABLE products (
    sku VARCHAR(100) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    aliases TEXT[] DEFAULT '{}', -- ["1 case", "24 bottles"]
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Orders table with all tracking fields
CREATE TABLE orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID REFERENCES customers(id),
    order_display_id VARCHAR(20) UNIQUE NOT NULL, -- OR33914904395 format
    status VARCHAR(50) NOT NULL DEFAULT 'pending', -- pending|paid|packed|delivered
    
    -- Order details
    customer_name VARCHAR(255) NOT NULL,
    phone VARCHAR(20),
    items_text TEXT NOT NULL,           -- JSON of items
    locker_name VARCHAR(255) NOT NULL,
    locker_address TEXT NOT NULL,       -- "suburb, province"
    
    -- Pricing
    total_amount DECIMAL(10,2) NOT NULL,
    
    -- Payment (admin fills this)
    payment_reference VARCHAR(255),
    payment_verified BOOLEAN DEFAULT FALSE,
    payment_verified_at TIMESTAMP,
    payment_verified_by VARCHAR(255),
    
    -- Fulfillment (admin fills this)  
    waybill_number VARCHAR(255),
    waybill_added_at TIMESTAMP,
    waybill_added_by VARCHAR(255),
    pudo_drop_date DATE,
    
    -- Generated order form for admin
    formatted_order_form TEXT,
    
    -- Meta
    raw_telegram_message JSONB,
    confidence_score DECIMAL(3,2) DEFAULT 0.0,
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX idx_orders_status ON orders(status);
CREATE INDEX idx_orders_customer_id ON orders(customer_id);
CREATE INDEX idx_orders_created_at ON orders(created_at);
CREATE INDEX idx_customers_telegram_user_id ON customers(telegram_user_id);

-- Update timestamp triggers
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_customers_updated_at 
    BEFORE UPDATE ON customers 
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_orders_updated_at 
    BEFORE UPDATE ON orders 
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_products_updated_at 
    BEFORE UPDATE ON products 
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();