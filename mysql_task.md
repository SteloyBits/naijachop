# Task: Build an Inventory Management Database with MySQL

## Project Description

Create a MySQL database for a business called **NaijaMart**. The database should contain a table for managing the business's inventory.

The system should allow the business to store product information, retrieve products, filter and sort records, update product details and delete products.

All operations must be performed using SQL queries in MySQL.

## 1. Database Creation

Create a database named:

`naijamart_db`

Select the database after creating it.

## 2. Table Creation

Create a table named `products` with the following columns:

| Column | Data Type | Description |
|---|---|---|
| id | INT | Unique product ID (auto-increment). |
| name | VARCHAR(100) | Product name. |
| description | TEXT | Product description. |
| category | VARCHAR(100) | Product category. |
| price | DECIMAL(10,2) | Product price. |
| quantity | INT | Available stock quantity. |
| created_at | TIMESTAMP | Date the product was added. |

Apply appropriate constraints, including:

- PRIMARY KEY
- NOT NULL
- UNIQUE (where appropriate)
- DEFAULT values (where appropriate)
- AUTO_INCREMENT

## 3. Insert Records

Insert at least **10 different products** into the `products` table.

Use realistic Nigerian market products, such as:

- Rice
- Indomie noodles
- Beverages
- Electronics
- Household items
- Cooking oil
- Snacks

Ensure each product has appropriate values for all required columns.

## 4. Retrieve Records (SELECT)

Write SQL queries to perform the following operations:

1. Retrieve all products.
2. Retrieve only the product names, prices and quantities.
3. Retrieve products belonging to a particular category.
4. Retrieve products whose prices are above ₦5,000.
5. Retrieve products with quantities below 10.

## 5. Sorting and Limiting Records (ORDER BY and LIMIT)

Write SQL queries to:

1. Display products alphabetically by name.
2. Display products from the most expensive to the cheapest.
3. Retrieve the 5 cheapest products.
4. Retrieve the 3 products with the highest stock quantities.

## 6. Update Records (UPDATE)

Write SQL queries to perform the following operations:

1. Update the price of a particular product.
2. Update the quantity of a product.
3. Change the category of a particular product.

**Important:** Always use the WHERE clause to specify the record you want to update.

## 7. Delete Records (DELETE)

Write SQL queries to:

1. Delete a particular product using its ID.
2. Retrieve all products to verify that the product has been deleted.

**Important:** Always use the WHERE clause when deleting a specific record.

## 8. Technical Requirements

- Use MySQL to create and manage the database.
- Use appropriate SQL data types.
- Apply the required constraints when creating the table.
- Insert at least 10 product records.
- Use SELECT, WHERE, ORDER BY and LIMIT appropriately.
- Implement UPDATE and DELETE operations.
- Ensure your SQL queries execute successfully.
- Use meaningful and consistent naming conventions.

## 9. Submission Requirements

Submit the following:

1. A `.sql` file containing all the SQL queries used in the project.
2. Screenshots showing your database and table structure.
3. Screenshots showing the results of your SELECT, UPDATE and DELETE operations.

Ensure all queries are properly organised and execute successfully.

**Note:** This assessment focuses on basic MySQL operations. Do not use JOINs, foreign keys, multiple related tables or FastAPI integration. These will be covered in subsequent topics.