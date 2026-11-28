-- ============================================================================
-- NaijaMart Inventory Management Database (MySQL 8.0)
-- File: naijamart/naijamart_inventory.sql
-- Description: Complete SQL script covering database setup, single-table
--              schema creation, Nigerian market product seeding, retrieval,
--              sorting, limiting, updating, and deleting records.
-- ============================================================================


-- ============================================================================
-- SECTION 1: DATABASE CREATION
-- Create the naijamart_db database and select it for subsequent operations.
-- ============================================================================

-- 1.1 Create the naijamart_db database
CREATE DATABASE IF NOT EXISTS naijamart_db;

-- 1.2 Select the naijamart_db database
USE naijamart_db;


-- ============================================================================
-- SECTION 2: TABLE CREATION
-- Create the products table with appropriate MySQL data types and constraints
-- (PRIMARY KEY, AUTO_INCREMENT, NOT NULL, UNIQUE, DEFAULT, CHECK).
-- ============================================================================

-- 2.1 Reset products table for clean re-runs
DROP TABLE IF EXISTS products;

-- 2.2 Create the products table
CREATE TABLE products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT NOT NULL,
    category VARCHAR(100) NOT NULL,
    price DECIMAL(10, 2) NOT NULL CHECK (price > 0),
    quantity INT NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- 2.3 Inspect table columns and constraints
DESCRIBE products;

-- 2.4 Display full CREATE TABLE statement
SHOW CREATE TABLE products;


-- ============================================================================
-- SECTION 3: INSERT RECORDS
-- Insert 14 realistic Nigerian market products across 7 categories covering
-- prices above and below NGN 5,000 as well as low-stock (< 10) and well-stocked
-- (>= 10) inventory levels.
-- ============================================================================

-- 3.1 Seed 14 realistic Nigerian market products
INSERT INTO products (name, description, category, price, quantity)
VALUES
    (
        'Mama Gold Parboiled Rice (50kg)',
        'Premium Nigerian long-grain parboiled rice in a 50kg family-size bag.',
        'Rice & Grains',
        82500.00,
        15
    ),
    (
        'Ofada Local Brown Rice (5kg)',
        'Unpolished aromatic Ogun State Ofada brown rice, stone-free 5kg pack.',
        'Rice & Grains',
        12500.00,
        8
    ),
    (
        'Indomie Chicken Noodles (Carton of 40)',
        'Full carton of 40 packs of 70g Indomie Chicken flavour instant noodles.',
        'Noodles',
        9800.00,
        35
    ),
    (
        'Peak Evaporated Milk (Pack of 6 Tins)',
        'Half-dozen pack of creamy Peak full-cream evaporated milk 160g tins.',
        'Beverages',
        6500.00,
        24
    ),
    (
        'Nestle Milo Chocolate Drink (800g)',
        'Nutritious Activ-Go chocolate malt beverage refill pouch for hot or cold drinks.',
        'Beverages',
        7400.00,
        18
    ),
    (
        'Nestle Golden Morn Maize Cereal (900g)',
        'Wholesome Nigerian maize and soya breakfast cereal fortified with iron.',
        'Beverages',
        3600.00,
        22
    ),
    (
        'Binatone 16-Inch Standing Fan',
        'Durable 3-speed oscillating standing fan with quiet copper motor and sturdy base.',
        'Electronics',
        38000.00,
        6
    ),
    (
        'Qasa Rechargeable LED Lamp',
        'High-brightness rechargeable lantern with USB phone charging port and solar input.',
        'Electronics',
        14500.00,
        9
    ),
    (
        'Binatone 1.7L Electric Kettle',
        'Fast-boil cordless stainless steel electric kettle with auto shut-off protection.',
        'Electronics',
        18500.00,
        5
    ),
    (
        'Devon King''s Vegetable Oil (5L)',
        'Cholesterol-free pure refined vegetable cooking oil in a 5-litre jerrycan.',
        'Cooking Oil',
        16200.00,
        20
    ),
    (
        'Morning Fresh Dishwashing Liquid (700ml)',
        'Super-concentrated original lemon grease-cutting liquid dishwashing detergent.',
        'Household Items',
        2400.00,
        45
    ),
    (
        'Hypo Disinfectant Bleach (3.5L)',
        'Multi-purpose sodium hypochlorite laundry stain remover and surface disinfectant.',
        'Household Items',
        1950.00,
        40
    ),
    (
        'Gala Beef Sausage Roll (Pack of 12)',
        'Classic Nigerian savoury beef-filled pastry sausage rolls in a value pack of 12.',
        'Snacks',
        2800.00,
        50
    ),
    (
        'Crispy Nigerian Plantain Chips (Pack of 5)',
        'Lightly salted crunchy ripe plantain chips sealed for lasting freshness.',
        'Snacks',
        1500.00,
        7
    );


-- ============================================================================
-- SECTION 4: RETRIEVE RECORDS (SELECT)
-- Perform filtered and projected read operations on the products table.
-- ============================================================================

-- 4.1 Retrieve all products
SELECT * FROM products;

-- 4.2 Retrieve only product names, prices, and quantities
SELECT name, price, quantity FROM products;

-- 4.3 Retrieve products belonging to a particular category (Beverages)
SELECT * FROM products
WHERE category = 'Beverages';

-- 4.4 Retrieve products whose prices are above NGN 5,000
SELECT * FROM products
WHERE price > 5000.00;

-- 4.5 Retrieve products with quantities below 10 (low-stock alert)
SELECT * FROM products
WHERE quantity < 10;


-- ============================================================================
-- SECTION 5: SORTING AND LIMITING RECORDS (ORDER BY AND LIMIT)
-- Sort inventory records and retrieve top/bottom subsets.
-- ============================================================================

-- 5.1 Display products alphabetically by name (A to Z)
SELECT * FROM products
ORDER BY name ASC;

-- 5.2 Display products from the most expensive to the cheapest
SELECT * FROM products
ORDER BY price DESC;

-- 5.3 Retrieve the 5 cheapest products
SELECT * FROM products
ORDER BY price ASC
LIMIT 5;

-- 5.4 Retrieve the 3 products with the highest stock quantities
SELECT * FROM products
ORDER BY quantity DESC
LIMIT 3;


-- ============================================================================
-- SECTION 6: UPDATE RECORDS (UPDATE WITH WHERE)
-- Safely update specific product attributes using WHERE clauses, followed by
-- verification SELECT queries.
-- ============================================================================

-- 6.1 Update the price of a particular product (Mama Gold Parboiled Rice 50kg)
UPDATE products
SET price = 85000.00
WHERE id = 1;

-- Verify 6.1 price update
SELECT id, name, price
FROM products
WHERE id = 1;

-- 6.2 Update the quantity of a product (Restock Binatone 1.7L Electric Kettle)
UPDATE products
SET quantity = 25
WHERE id = 9;

-- Verify 6.2 quantity update
SELECT id, name, quantity
FROM products
WHERE id = 9;

-- 6.3 Change the category of a particular product (Nestle Golden Morn Maize Cereal)
UPDATE products
SET category = 'Breakfast & Cereals'
WHERE id = 6;

-- Verify 6.3 category update
SELECT id, name, category
FROM products
WHERE id = 6;


-- ============================================================================
-- SECTION 7: DELETE RECORDS (DELETE WITH WHERE)
-- Remove a specific product by ID and verify the remaining inventory.
-- ============================================================================

-- 7.1 Delete a particular product using its ID (Crispy Nigerian Plantain Chips)
DELETE FROM products
WHERE id = 14;

-- 7.2 Retrieve all products to verify that the product has been deleted
SELECT * FROM products;
