# NaijaMart Inventory Database

This folder contains the MySQL script for the NaijaMart inventory task (`naijamart_inventory.sql`).

## What's in the script

- Creates the `naijamart_db` database and selects it
- Creates the `products` table (`id`, `name`, `description`, `category`, `price`, `quantity`, `created_at`)
- Inserts 14 Nigerian market products
- Runs SELECT queries to filter by category, price, and low stock
- Sorts and limits results with `ORDER BY` and `LIMIT`
- Updates product price, stock quantity, and category using `WHERE`
- Deletes a product by ID and checks the remaining rows

## How to run it

In MySQL Workbench:
1. Connect to your local MySQL server.
2. Open `naijamart_inventory.sql` (File > Open SQL Script).
3. Run the script or highlight individual queries to run them one by one.

Or from the MySQL command line:

```sql
SOURCE naijamart/naijamart_inventory.sql;
```
## Workbench Screenshots
![Create Database](./screenshots/Screenshot_2.png)
![Create Table](./screenshots/Screenshot_6.png)
![Insert Values](./screenshots/Screenshot_8.png)
![Update Value](./screenshots/Screenshot_13.png)
![Delete Value](./screenshots/Screenshot_11.png)