# NaijaMart Inventory Management Database (`naijamart_db`)

Standalone MySQL 8.0 inventory management database for **NaijaMart**, built strictly according to [`mysql_task.md`](../mysql_task.md).

> **Scope Compliance:** This project intentionally uses basic single-table MySQL operations on `naijamart_db.products` only — no JOINs, no foreign keys, no multiple related tables, and no FastAPI integration.

---

## Directory Contents

| File | Description |
| --- | --- |
| [`naijamart_inventory.sql`](./naijamart_inventory.sql) | Complete, idempotent MySQL 8.0 script covering Sections 1–7 of `mysql_task.md`. |
| [`verify_sql.py`](./verify_sql.py) | Automated static, in-memory, constraint, and optional live MySQL 8.0 verification script. |
| [`query_outputs.md`](./query_outputs.md) | Verified schema definition and formatted Markdown output tables for every query. |
| [`README.md`](./README.md) | Documentation, execution instructions, and submission screenshot guide. |

---

## Database & Table Schema

- **Database:** `naijamart_db`
- **Table:** `products`

| Column | Data Type | Constraints | Description |
| --- | --- | --- | --- |
| `id` | `INT` | `PRIMARY KEY`, `AUTO_INCREMENT` | Unique auto-incrementing product identifier |
| `name` | `VARCHAR(100)` | `NOT NULL`, `UNIQUE` | Unique product name |
| `description` | `TEXT` | `NOT NULL` | Detailed product description |
| `category` | `VARCHAR(100)` | `NOT NULL` | Product category |
| `price` | `DECIMAL(10, 2)` | `NOT NULL`, `CHECK (price > 0)` | Unit price in Nigerian Naira (₦) |
| `quantity` | `INT` | `NOT NULL`, `DEFAULT 0`, `CHECK (quantity >= 0)` | Available stock count |
| `created_at` | `TIMESTAMP` | `NOT NULL`, `DEFAULT CURRENT_TIMESTAMP` | Timestamp when product was added |

---

## Seed Dataset Summary

`naijamart_inventory.sql` inserts **14 realistic Nigerian market products** across **7 categories** (`Rice & Grains`, `Noodles`, `Beverages`, `Electronics`, `Cooking Oil`, `Household Items`, and `Snacks`):

- **Price distribution:** 9 products priced above ₦5,000 and 5 products priced at or below ₦5,000 (ranging from ₦1,500.00 to ₦82,500.00).
- **Stock distribution:** 5 low-stock products (`quantity < 10`) and 9 well-stocked products (`quantity >= 10`).
- **Mutation coverage:**
  - `UPDATE` #1 adjusts `id = 1` (*Mama Gold Parboiled Rice 50kg*) price from `82500.00` to `85000.00`.
  - `UPDATE` #2 restocks `id = 9` (*Binatone 1.7L Electric Kettle*) quantity from `5` to `25`.
  - `UPDATE` #3 recategorizes `id = 6` (*Nestle Golden Morn Maize Cereal*) from `'Beverages'` to `'Breakfast & Cereals'`.
  - `DELETE` removes `id = 14` (*Crispy Nigerian Plantain Chips*), leaving 13 verified records.

---

## How to Run in MySQL 8.0

### Option A — MySQL Command-Line Client (Windows PowerShell)

```powershell
# Run the full script and display formatted result tables
Get-Content naijamart\naijamart_inventory.sql -Raw | & "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p --table
```

Or interactively inside the MySQL shell:

```powershell
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p
```

```sql
SOURCE /path/to/repo/naijamart/naijamart_inventory.sql;
```

### Option B — MySQL Workbench

1. Open **MySQL Workbench** and connect to your local MySQL 8.0 server.
2. Click **File → Open SQL Script...** and select `naijamart/naijamart_inventory.sql`.
3. Click the **Execute** (lightning bolt) icon to run the entire script, or highlight individual sections (Sections 1–7) and press `Ctrl+Shift+Enter` to inspect each result grid step by step.

---

## Automated Verification (`verify_sql.py`)

Run static compliance checks, in-memory SQL execution assertions, and constraint enforcement tests (read-only by default; does not modify `query_outputs.md`):

```powershell
python naijamart/verify_sql.py
```

To regenerate `naijamart/query_outputs.md` with fresh formatted result tables:

```powershell
python naijamart/verify_sql.py --write-outputs
```

To also execute `naijamart_inventory.sql` live against your local MySQL 8.0 server:

```powershell
python naijamart/verify_sql.py --mysql --user root --password YOUR_PASSWORD --verbose
```

Supported CLI flags:
- `--write-outputs`: Regenerate `naijamart/query_outputs.md` from verified query results (opt-in so default verification runs keep the Git working tree clean).
- `--mysql`: Execute the `.sql` script directly through `mysql.exe` (defaults to `C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe` or `mysql` on `PATH`).
- `--host`, `--port`, `--user`, `--password`, `--mysql-bin`: Customize MySQL connection settings.
- `--verbose`: Print raw MySQL CLI output tables when using `--mysql`.

---

## Submission Screenshot Guide (Section 9)

To satisfy Section 9 of `mysql_task.md`, capture the following screenshots in MySQL Workbench or the MySQL CLI:

1. **Database & Table Structure**
   - Run `SHOW DATABASES LIKE 'naijamart_db';`, `DESCRIBE products;`, and `SHOW CREATE TABLE products;`.
   - Capture the schema grid showing all 7 columns, data types, `PRI`/`UNI` keys, defaults, and `auto_increment`.
2. **SELECT Operations (Section 4)**
   - Capture outputs for `SELECT * FROM products;` (14 rows), `SELECT name, price, quantity FROM products;`, `WHERE category = 'Beverages'` (3 rows), `WHERE price > 5000.00` (9 rows), and `WHERE quantity < 10` (5 rows).
3. **Sorting & Limiting (Section 5)**
   - Capture outputs for `ORDER BY name ASC`, `ORDER BY price DESC`, `ORDER BY price ASC LIMIT 5`, and `ORDER BY quantity DESC LIMIT 3`.
4. **UPDATE Operations (Section 6)**
   - Capture each `UPDATE ... WHERE id = ...;` confirmation alongside its verification `SELECT` output (`id = 1` price = `85000.00`, `id = 9` quantity = `25`, `id = 6` category = `'Breakfast & Cereals'`).
5. **DELETE Operation & Final Verification (Section 7)**
   - Capture `DELETE FROM products WHERE id = 14;` and the subsequent `SELECT * FROM products;` showing 13 remaining rows with `id = 14` removed.

Reference outputs for every query are already documented in [`query_outputs.md`](./query_outputs.md).
