-- Seed data for NLP Order Chatbot
-- Insert initial product catalog

INSERT INTO products (sku, name, price, aliases) VALUES
('24-bottles', '24 Bottles Case', 180.00, ARRAY['1 case', '24 bottles', 'one case', 'case']),
('36-bottles', '36 Bottles', 220.00, ARRAY['36 bottles', 'thirty six bottles']),
('20-sprays', '20 Spray Bottles', 150.00, ARRAY['20 sprays', '20 spray bottles', 'twenty sprays']),
('24-bottles-20-sprays', '24 Bottles + 20 Sprays Combo', 180.00, ARRAY['24 bottles plus 20 sprays', '24 bottles + 20 sprays', '24 bottles and 20 sprays']),
('48-bottles', '48 Bottles (2 Cases)', 360.00, ARRAY['48 bottles', '2 cases', 'two cases', 'forty eight bottles'])
ON CONFLICT (sku) DO UPDATE SET
    name = EXCLUDED.name,
    price = EXCLUDED.price,
    aliases = EXCLUDED.aliases,
    updated_at = NOW();

-- Insert test customer (optional, for testing)
INSERT INTO customers (name, phone, telegram_user_id) VALUES
('Test Customer', '0821234567', 'test_user_123')
ON CONFLICT (telegram_user_id) DO NOTHING;

-- Create indexes if they don't exist
CREATE INDEX IF NOT EXISTS idx_products_aliases ON products USING GIN (aliases);
CREATE INDEX IF NOT EXISTS idx_orders_display_id ON orders(order_display_id);

-- Display confirmation
SELECT 'Products seeded successfully' as status;
SELECT sku, name, price FROM products ORDER BY sku;