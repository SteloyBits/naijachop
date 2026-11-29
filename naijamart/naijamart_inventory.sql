-- Create the naijamart_db database
CREATE DATABASE IF NOT EXISTS naijamart_db;

-- Select the naijamart_db database
USE naijamart_db;

-- Drop the products table if it already exists
DROP TABLE IF EXISTS products;

-- Create the products table with constraints
CREATE TABLE products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT NOT NULL,
    category VARCHAR(100) NOT NULL,
    price DECIMAL(10, 2) NOT NULL CHECK (price > 0),
    quantity INT NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- View the products table structure
DESCRIBE products;

-- Display the full CREATE TABLE statement for products
SHOW CREATE TABLE products;

-- Insert 14 Nigerian market products into the products table
INSERT INTO products (name, description, category, price, quantity)
VALUES
    ('Mama Gold Parboiled Rice (50kg)', 'Premium Nigerian long-grain parboiled rice in a 50kg family-size bag.', 'Rice & Grains', 82500.00, 15),
    ('Ofada Local Brown Rice (5kg)', 'Unpolished aromatic Ogun State Ofada brown rice, stone-free 5kg pack.', 'Rice & Grains', 12500.00, 8),
    ('Indomie Chicken Noodles (Carton of 40)', 'Full carton of 40 packs of 70g Indomie Chicken flavour instant noodles.', 'Noodles', 9800.00, 35),
    ('Peak Evaporated Milk (Pack of 6 Tins)', 'Half-dozen pack of creamy Peak full-cream evaporated milk 160g tins.', 'Beverages', 6500.00, 24),
    ('Nestle Milo Chocolate Drink (800g)', 'Nutritious Activ-Go chocolate malt beverage refill pouch for hot or cold drinks.', 'Beverages', 7400.00, 18),
    ('Nestle Golden Morn Maize Cereal (900g)', 'Wholesome Nigerian maize and soya breakfast cereal fortified with iron.', 'Beverages', 3600.00, 22),
    ('Binatone 16-Inch Standing Fan', 'Durable 3-speed oscillating standing fan with quiet copper motor and sturdy base.', 'Electronics', 38000.00, 6),
    ('Qasa Rechargeable LED Lamp', 'High-brightness rechargeable lantern with USB phone charging port and solar input.', 'Electronics', 14500.00, 9),
    ('Binatone 1.7L Electric Kettle', 'Fast-boil cordless stainless steel electric kettle with auto shut-off protection.', 'Electronics', 18500.00, 5),
    ('Devon King''s Vegetable Oil (5L)', 'Cholesterol-free pure refined vegetable cooking oil in a 5-litre jerrycan.', 'Cooking Oil', 16200.00, 20),
    ('Morning Fresh Dishwashing Liquid (700ml)', 'Super-concentrated original lemon grease-cutting liquid dishwashing detergent.', 'Household Items', 2400.00, 45),
    ('Hypo Disinfectant Bleach (3.5L)', 'Multi-purpose sodium hypochlorite laundry stain remover and surface disinfectant.', 'Household Items', 1950.00, 40),
    ('Gala Beef Sausage Roll (Pack of 12)', 'Classic Nigerian savoury beef-filled pastry sausage rolls in a value pack of 12.', 'Snacks', 2800.00, 50),
    ('Crispy Nigerian Plantain Chips (Pack of 5)', 'Lightly salted crunchy ripe plantain chips sealed for lasting freshness.', 'Snacks', 1500.00, 7);

-- Retrieve all products
SELECT * FROM products;

-- Retrieve only product names, prices, and quantities
SELECT name, price, quantity FROM products;

-- Retrieve products in the Beverages category
SELECT * FROM products
WHERE category = 'Beverages';

-- Retrieve products priced above 5,000
SELECT * FROM products
WHERE price > 5000.00;

-- Retrieve products with stock quantities below 10
SELECT * FROM products
WHERE quantity < 10;

-- Display products alphabetically by name
SELECT * FROM products
ORDER BY name ASC;

-- Display products from most expensive to cheapest
SELECT * FROM products
ORDER BY price DESC;

-- Retrieve the 5 cheapest products
SELECT * FROM products
ORDER BY price ASC
LIMIT 5;

-- Retrieve the 3 products with the highest stock quantities
SELECT * FROM products
ORDER BY quantity DESC
LIMIT 3;

-- Update the price of Mama Gold Parboiled Rice (50kg)
UPDATE products
SET price = 85000.00
WHERE id = 1;

-- Verify the updated price for product ID 1
SELECT id, name, price
FROM products
WHERE id = 1;

-- Update the stock quantity of Binatone 1.7L Electric Kettle
UPDATE products
SET quantity = 25
WHERE id = 9;

-- Verify the updated quantity for product ID 9
SELECT id, name, quantity
FROM products
WHERE id = 9;

-- Change the category of Nestle Golden Morn Maize Cereal
UPDATE products
SET category = 'Breakfast & Cereals'
WHERE id = 6;

-- Verify the updated category for product ID 6
SELECT id, name, category
FROM products
WHERE id = 6;

-- Delete Crispy Nigerian Plantain Chips using its ID
DELETE FROM products
WHERE id = 14;

-- Retrieve all remaining products to verify deletion
SELECT * FROM products;
