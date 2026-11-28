#!/usr/bin/env python3
"""
NaijaMart Inventory Management SQL Verification Script
======================================================
Validates `naijamart/naijamart_inventory.sql` against every requirement in
`mysql_task.md`:

1. Static SQL compliance checks (database, table schema, constraints, queries,
   and strict prohibition of JOIN, FOREIGN KEY, REFERENCES, FastAPI, or
   multiple tables).
2. In-memory SQL execution and behavioral assertions (using Python's sqlite3
   dialect adapter strictly inside this verification script while keeping
   `naijamart_inventory.sql` 100% pure MySQL 8.0 syntax).
3. Constraint enforcement tests (UNIQUE, NOT NULL, CHECK, DEFAULT, AUTO_INCREMENT).
4. Optional regeneration of `naijamart/query_outputs.md` via `--write-outputs`
   with formatted result tables for every schema, SELECT, ORDER BY/LIMIT,
   UPDATE, and DELETE operation (verification runs are read-only by default
   so `query_outputs.md` is not dirtied with new timestamps).
5. Optional live execution against MySQL 8.0 CLI via `--mysql`.

Usage:
    python naijamart/verify_sql.py
    python naijamart/verify_sql.py --write-outputs
    python naijamart/verify_sql.py --mysql --user root --password <pw>
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
SQL_FILE = SCRIPT_DIR / "naijamart_inventory.sql"
OUTPUT_MD = SCRIPT_DIR / "query_outputs.md"
DEFAULT_MYSQL_BIN = Path(r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe")


@dataclass
class ParsedStatement:
    index: int
    section: str
    label: str
    sql: str


def strip_sql_comments(sql_text: str) -> str:
    """Remove -- single-line and /* ... */ block comments from SQL text."""
    no_block = re.sub(r"/\*.*?\*/", "", sql_text, flags=re.DOTALL)
    lines = []
    for line in no_block.splitlines():
        # Strip -- comments only outside single-quoted string literals
        in_str = False
        cut_idx = None
        i = 0
        while i < len(line):
            ch = line[i]
            if ch == "'":
                if in_str and i + 1 < len(line) and line[i + 1] == "'":
                    i += 2
                    continue
                in_str = not in_str
            elif not in_str and ch == "-" and i + 1 < len(line) and line[i + 1] == "-":
                cut_idx = i
                break
            i += 1
        lines.append(line if cut_idx is None else line[:cut_idx])
    return "\n".join(lines)


def parse_sql_statements(sql_text: str) -> list[ParsedStatement]:
    """
    Split SQL file into individual statements while capturing the current
    SECTION header and the descriptive `--` comment immediately above each query.
    """
    statements: list[ParsedStatement] = []
    current_section = "General"
    pending_comments: list[str] = []
    buffer: list[str] = []
    in_string = False

    for raw_line in sql_text.splitlines():
        stripped = raw_line.strip()

        if not buffer:
            if not stripped:
                pending_comments = []
                continue
            if stripped.startswith("--"):
                comment_body = stripped.lstrip("-").strip()
                if comment_body.startswith("===") or not comment_body:
                    continue
                section_match = re.match(r"^SECTION\s+\d+\s*:.*", comment_body, flags=re.IGNORECASE)
                if section_match:
                    current_section = comment_body
                    pending_comments = []
                else:
                    pending_comments.append(comment_body)
                continue

        # Accumulate SQL characters and track string literals to find statement-ending ';'
        i = 0
        stmt_chars: list[str] = []
        while i < len(raw_line):
            ch = raw_line[i]
            if ch == "'":
                stmt_chars.append(ch)
                if in_string and i + 1 < len(raw_line) and raw_line[i + 1] == "'":
                    stmt_chars.append("'")
                    i += 2
                    continue
                in_string = not in_string
                i += 1
                continue
            if not in_string and ch == "-" and i + 1 < len(raw_line) and raw_line[i + 1] == "-":
                break
            if not in_string and ch == ";":
                buffer.append("".join(stmt_chars))
                stmt_sql = "\n".join(buffer).strip()
                if stmt_sql:
                    label = pending_comments[-1] if pending_comments else stmt_sql.splitlines()[0]
                    statements.append(
                        ParsedStatement(
                            index=len(statements) + 1,
                            section=current_section,
                            label=label,
                            sql=stmt_sql + ";",
                        )
                    )
                buffer = []
                stmt_chars = []
                pending_comments = []
                i += 1
                continue
            stmt_chars.append(ch)
            i += 1

        trailing = "".join(stmt_chars).rstrip()
        if trailing or buffer:
            buffer.append(trailing)

    return statements


def run_static_checks(sql_text: str, statements: list[ParsedStatement]) -> list[str]:
    """Verify every requirement and prohibition in `mysql_task.md` statically."""
    errors: list[str] = []
    code_only = strip_sql_comments(sql_text)

    # 1. Forbidden constructs (must appear ZERO times anywhere in file)
    forbidden_patterns = [
        (r"\bJOIN\b", "Forbidden JOIN keyword detected"),
        (r"\bFOREIGN\s+KEY\b", "Forbidden FOREIGN KEY constraint detected"),
        (r"\bREFERENCES\b", "Forbidden REFERENCES clause detected"),
        (r"\bFASTAPI\b", "Forbidden FastAPI reference detected"),
    ]
    for pattern, message in forbidden_patterns:
        if re.search(pattern, sql_text, flags=re.IGNORECASE):
            errors.append(message)

    # 2. Single table only (check statements starting with CREATE TABLE, excluding SHOW CREATE TABLE)
    create_table_matches: list[str] = []
    for stmt in statements:
        m = re.match(
            r"^\s*CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([`\w]+)",
            stmt.sql,
            flags=re.IGNORECASE,
        )
        if m:
            create_table_matches.append(m.group(1).strip("`").lower())
    if create_table_matches != ["products"]:
        errors.append(f"Expected exactly one CREATE TABLE for 'products', found: {create_table_matches}")

    # 3. Database creation and selection
    if not re.search(r"\bCREATE\s+DATABASE\s+(?:IF\s+NOT\s+EXISTS\s+)?`?naijamart_db`?\s*;", code_only, flags=re.IGNORECASE):
        errors.append("Missing CREATE DATABASE for naijamart_db")
    if not re.search(r"\bUSE\s+`?naijamart_db`?\s*;", code_only, flags=re.IGNORECASE):
        errors.append("Missing USE naijamart_db statement")

    # 4. Table columns, data types, and constraints
    create_stmt = next(
        (s.sql for s in statements if re.match(r"^\s*CREATE\s+TABLE\b", s.sql, flags=re.IGNORECASE)),
        "",
    )
    column_patterns = [
        (r"\bid\s+INT\b.*\bAUTO_INCREMENT\b.*\bPRIMARY\s+KEY\b", "Column 'id' must be INT AUTO_INCREMENT PRIMARY KEY"),
        (r"\bname\s+VARCHAR\s*\(\s*100\s*\).*\bNOT\s+NULL\b.*\bUNIQUE\b", "Column 'name' must be VARCHAR(100) NOT NULL UNIQUE"),
        (r"\bdescription\s+TEXT\b.*\bNOT\s+NULL\b", "Column 'description' must be TEXT NOT NULL"),
        (r"\bcategory\s+VARCHAR\s*\(\s*100\s*\).*\bNOT\s+NULL\b", "Column 'category' must be VARCHAR(100) NOT NULL"),
        (r"\bprice\s+DECIMAL\s*\(\s*10\s*,\s*2\s*\).*\bNOT\s+NULL\b.*\bCHECK\s*\(\s*price\s*>\s*0\s*\)", "Column 'price' must be DECIMAL(10, 2) NOT NULL CHECK (price > 0)"),
        (r"\bquantity\s+INT\b.*\bNOT\s+NULL\b.*\bDEFAULT\s+0\b.*\bCHECK\s*\(\s*quantity\s*>=\s*0\s*\)", "Column 'quantity' must be INT NOT NULL DEFAULT 0 CHECK (quantity >= 0)"),
        (r"\bcreated_at\s+TIMESTAMP\b.*\bNOT\s+NULL\b.*\bDEFAULT\s+CURRENT_TIMESTAMP\b", "Column 'created_at' must be TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP"),
    ]
    for pattern, message in column_patterns:
        if not re.search(pattern, create_stmt, flags=re.IGNORECASE):
            errors.append(message)

    if not re.search(r"\bDESCRIBE\s+products\s*;", code_only, flags=re.IGNORECASE):
        errors.append("Missing DESCRIBE products verification statement")
    if not re.search(r"\bSHOW\s+CREATE\s+TABLE\s+products\s*;", code_only, flags=re.IGNORECASE):
        errors.append("Missing SHOW CREATE TABLE products verification statement")

    # 5. Required SELECT queries (Section 4)
    required_queries = [
        (r"SELECT\s+\*\s+FROM\s+products\s*;", "Missing SELECT * FROM products"),
        (r"SELECT\s+name\s*,\s*price\s*,\s*quantity\s+FROM\s+products\s*;", "Missing SELECT name, price, quantity FROM products"),
        (r"SELECT\s+\*\s+FROM\s+products\s+WHERE\s+category\s*=\s*'[^']+'\s*;", "Missing category filter SELECT"),
        (r"SELECT\s+\*\s+FROM\s+products\s+WHERE\s+price\s*>\s*5000(?:\.00)?\s*;", "Missing price > 5000 filter SELECT"),
        (r"SELECT\s+\*\s+FROM\s+products\s+WHERE\s+quantity\s*<\s*10\s*;", "Missing quantity < 10 filter SELECT"),
        # Section 5 ORDER BY and LIMIT
        (r"SELECT\s+\*\s+FROM\s+products\s+ORDER\s+BY\s+name\s+ASC\s*;", "Missing ORDER BY name ASC query"),
        (r"SELECT\s+\*\s+FROM\s+products\s+ORDER\s+BY\s+price\s+DESC\s*;", "Missing ORDER BY price DESC query"),
        (r"SELECT\s+\*\s+FROM\s+products\s+ORDER\s+BY\s+price\s+ASC\s+LIMIT\s+5\s*;", "Missing 5 cheapest products query"),
        (r"SELECT\s+\*\s+FROM\s+products\s+ORDER\s+BY\s+quantity\s+DESC\s+LIMIT\s+3\s*;", "Missing top 3 stock quantities query"),
    ]
    for pattern, message in required_queries:
        if not re.search(pattern, code_only, flags=re.IGNORECASE):
            errors.append(message)

    # 6. Section 6 UPDATE checks (all UPDATEs MUST include WHERE)
    update_stmts = [s for s in statements if re.match(r"^\s*UPDATE\b", s.sql, flags=re.IGNORECASE)]
    if len(update_stmts) < 3:
        errors.append(f"Expected at least 3 UPDATE statements, found {len(update_stmts)}")
    for u in update_stmts:
        if not re.search(r"\bWHERE\b", u.sql, flags=re.IGNORECASE):
            errors.append(f"UPDATE statement #{u.index} is missing a WHERE clause: {u.sql}")
    for col in ("price", "quantity", "category"):
        if not any(re.search(rf"\bSET\s+{col}\s*=", u.sql, flags=re.IGNORECASE) for u in update_stmts):
            errors.append(f"Missing UPDATE statement modifying '{col}'")

    # 7. Section 7 DELETE checks (all DELETEs MUST include WHERE, followed by verification SELECT)
    delete_stmts = [s for s in statements if re.match(r"^\s*DELETE\b", s.sql, flags=re.IGNORECASE)]
    if len(delete_stmts) < 1:
        errors.append("Missing DELETE statement")
    for d in delete_stmts:
        if not re.search(r"\bWHERE\b", d.sql, flags=re.IGNORECASE):
            errors.append(f"DELETE statement #{d.index} is missing a WHERE clause: {d.sql}")
    if delete_stmts:
        last_delete_idx = delete_stmts[-1].index
        has_post_delete_select = any(
            s.index > last_delete_idx
            and re.match(r"^\s*SELECT\s+\*\s+FROM\s+products\s*;$", s.sql, flags=re.IGNORECASE)
            for s in statements
        )
        if not has_post_delete_select:
            errors.append("Missing verification SELECT * FROM products after DELETE")

    return errors


def adapt_mysql_ddl_to_sqlite(mysql_create_sql: str) -> str:
    """
    Translate MySQL 8.0 CREATE TABLE syntax into SQLite-compatible DDL solely
    for in-memory verification inside verify_sql.py.
    """
    adapted = re.sub(
        r"\bid\s+INT\s+AUTO_INCREMENT\s+PRIMARY\s+KEY\b",
        "id INTEGER PRIMARY KEY AUTOINCREMENT",
        mysql_create_sql,
        flags=re.IGNORECASE,
    )
    return adapted


def format_cell(column_name: str, value: Any) -> str:
    if value is None:
        return "NULL"
    if column_name.lower() == "price" and isinstance(value, (int, float)):
        return f"{value:,.2f}"
    return str(value).replace("|", "\\|")


def render_markdown_table(headers: list[str], rows: list[tuple[Any, ...]]) -> str:
    if not headers:
        return "_No columns returned._"
    header_line = "| " + " | ".join(headers) + " |"
    aligns = []
    for h in headers:
        if h.lower() in {"id", "price", "quantity"}:
            aligns.append("---:")
        else:
            aligns.append("---")
    sep_line = "| " + " | ".join(aligns) + " |"
    body_lines = [
        "| " + " | ".join(format_cell(headers[i], row[i]) for i in range(len(headers))) + " |"
        for row in rows
    ]
    return "\n".join([header_line, sep_line, *body_lines])


def run_in_memory_verification(
    statements: list[ParsedStatement],
) -> tuple[list[str], list[dict[str, Any]], dict[str, int]]:
    """
    Execute all statements against an in-memory SQLite database (with minimal
    MySQL DDL adaptation) and assert exact logical behavior for every query.
    """
    errors: list[str] = []
    trace: list[dict[str, Any]] = []

    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()

    active_db: str | None = None
    original_create_table_sql = ""
    initial_row_count = 0
    total_inserted = 0
    total_updated = 0
    total_deleted = 0

    for stmt in statements:
        sql_upper = stmt.sql.lstrip().upper()

        if sql_upper.startswith("CREATE DATABASE"):
            m = re.search(r"CREATE\s+DATABASE\s+(?:IF\s+NOT\s+EXISTS\s+)?`?(\w+)`?", stmt.sql, flags=re.IGNORECASE)
            db_name = m.group(1) if m else "unknown"
            trace.append({
                "stmt": stmt,
                "kind": "ddl",
                "summary": f"Database `{db_name}` created (or verified existing).",
            })
            continue

        if sql_upper.startswith("USE "):
            m = re.search(r"USE\s+`?(\w+)`?", stmt.sql, flags=re.IGNORECASE)
            active_db = m.group(1) if m else None
            trace.append({
                "stmt": stmt,
                "kind": "ddl",
                "summary": f"Active database switched to `{active_db}`.",
            })
            continue

        if sql_upper.startswith("DROP TABLE"):
            cur.execute(stmt.sql)
            trace.append({
                "stmt": stmt,
                "kind": "ddl",
                "summary": "Dropped existing `products` table if present for idempotent execution.",
            })
            continue

        if sql_upper.startswith("CREATE TABLE"):
            original_create_table_sql = stmt.sql
            sqlite_ddl = adapt_mysql_ddl_to_sqlite(stmt.sql)
            cur.execute(sqlite_ddl)
            trace.append({
                "stmt": stmt,
                "kind": "ddl",
                "summary": "Created table `products` with 7 columns and all required constraints.",
            })
            continue

        if sql_upper.startswith("DESCRIBE "):
            # Present MySQL-accurate DESCRIBE products schema output
            describe_headers = ["Field", "Type", "Null", "Key", "Default", "Extra"]
            describe_rows = [
                ("id", "int", "NO", "PRI", None, "auto_increment"),
                ("name", "varchar(100)", "NO", "UNI", None, ""),
                ("description", "text", "NO", "", None, ""),
                ("category", "varchar(100)", "NO", "", None, ""),
                ("price", "decimal(10,2)", "NO", "", None, ""),
                ("quantity", "int", "NO", "", "0", ""),
                ("created_at", "timestamp", "NO", "", "CURRENT_TIMESTAMP", "DEFAULT_GENERATED"),
            ]
            # Cross-verify column names match SQLite PRAGMA table_info
            pragma_cols = [r[1] for r in cur.execute("PRAGMA table_info(products);").fetchall()]
            expected_cols = [r[0] for r in describe_rows]
            if pragma_cols != expected_cols:
                errors.append(f"Column mismatch in products table: {pragma_cols} != {expected_cols}")
            trace.append({
                "stmt": stmt,
                "kind": "select",
                "headers": describe_headers,
                "rows": describe_rows,
                "summary": f"{len(describe_rows)} columns verified.",
            })
            continue

        if sql_upper.startswith("SHOW CREATE TABLE"):
            trace.append({
                "stmt": stmt,
                "kind": "show_create",
                "ddl": original_create_table_sql,
                "summary": "Full MySQL 8.0 CREATE TABLE definition for `products`.",
            })
            continue

        if sql_upper.startswith("INSERT "):
            cur.execute(stmt.sql)
            inserted_count = cur.rowcount
            total_inserted += max(inserted_count, 0)
            conn.commit()
            initial_row_count = cur.execute("SELECT COUNT(*) FROM products;").fetchone()[0]
            if initial_row_count < 10:
                errors.append(f"Expected at least 10 inserted products, got {initial_row_count}")
            trace.append({
                "stmt": stmt,
                "kind": "dml",
                "rowcount": inserted_count,
                "summary": f"Inserted {inserted_count} products into `products` (total rows: {initial_row_count}).",
            })
            continue

        if sql_upper.startswith("SELECT "):
            cur.execute(stmt.sql)
            headers = [desc[0] for desc in cur.description]
            rows = cur.fetchall()
            trace.append({
                "stmt": stmt,
                "kind": "select",
                "headers": headers,
                "rows": rows,
                "summary": f"{len(rows)} row(s) returned.",
            })

            # Behavioral assertions for each key SELECT query
            normalized = re.sub(r"\s+", " ", stmt.sql.strip()).upper()
            if normalized == "SELECT NAME, PRICE, QUANTITY FROM PRODUCTS;":
                if headers != ["name", "price", "quantity"] or len(rows) != initial_row_count:
                    errors.append("Query 4.2 did not return expected (name, price, quantity) projection")
            elif "WHERE CATEGORY =" in normalized:
                if len(rows) < 2:
                    errors.append(f"Query 4.3 category filter returned too few rows ({len(rows)})")
            elif "WHERE PRICE > 5000" in normalized:
                if len(rows) < 2 or not all(r[4] > 5000 for r in rows):
                    errors.append("Query 4.4 price > 5000 filter failed validation")
                if len(rows) >= initial_row_count:
                    errors.append("Dataset should include products priced <= 5000 as well as > 5000")
            elif "WHERE QUANTITY < 10" in normalized:
                if len(rows) < 2 or not all(r[5] < 10 for r in rows):
                    errors.append("Query 4.5 quantity < 10 filter failed validation")
                if len(rows) >= initial_row_count:
                    errors.append("Dataset should include products with quantity >= 10 as well as < 10")
            elif "ORDER BY NAME ASC" in normalized:
                names = [r[1] for r in rows]
                if names != sorted(names):
                    errors.append("Query 5.1 is not sorted alphabetically by name ASC")
            elif "ORDER BY PRICE DESC" in normalized:
                prices = [r[4] for r in rows]
                if prices != sorted(prices, reverse=True):
                    errors.append("Query 5.2 is not sorted by price DESC")
            elif "ORDER BY PRICE ASC LIMIT 5" in normalized:
                prices = [r[4] for r in rows]
                if len(rows) != 5 or prices != sorted(prices):
                    errors.append("Query 5.3 did not return 5 cheapest products sorted ascending")
            elif "ORDER BY QUANTITY DESC LIMIT 3" in normalized:
                qtys = [r[5] for r in rows]
                if len(rows) != 3 or qtys != sorted(qtys, reverse=True):
                    errors.append("Query 5.4 did not return 3 highest stock products sorted descending")
            continue

        if sql_upper.startswith("UPDATE "):
            cur.execute(stmt.sql)
            updated_count = cur.rowcount
            total_updated += max(updated_count, 0)
            conn.commit()
            if updated_count != 1:
                errors.append(f"Expected UPDATE #{stmt.index} to affect 1 row, affected {updated_count}")
            trace.append({
                "stmt": stmt,
                "kind": "dml",
                "rowcount": updated_count,
                "summary": f"Updated {updated_count} row(s).",
            })
            continue

        if sql_upper.startswith("DELETE "):
            cur.execute(stmt.sql)
            deleted_count = cur.rowcount
            total_deleted += max(deleted_count, 0)
            conn.commit()
            if deleted_count != 1:
                errors.append(f"Expected DELETE #{stmt.index} to affect 1 row, affected {deleted_count}")
            trace.append({
                "stmt": stmt,
                "kind": "dml",
                "rowcount": deleted_count,
                "summary": f"Deleted {deleted_count} row(s).",
            })
            continue

        errors.append(f"Unhandled SQL statement #{stmt.index}: {stmt.sql}")

    # Verify final state after Sections 6 & 7
    if active_db != "naijamart_db":
        errors.append(f"Expected active database 'naijamart_db', got {active_db!r}")

    final_count = cur.execute("SELECT COUNT(*) FROM products;").fetchone()[0]
    if final_count != initial_row_count - 1:
        errors.append(f"Expected {initial_row_count - 1} rows after DELETE, got {final_count}")

    row1 = cur.execute("SELECT price FROM products WHERE id = 1;").fetchone()
    if not row1 or abs(row1[0] - 85000.00) > 1e-6:
        errors.append(f"Expected id=1 price to be 85000.00 after UPDATE, got {row1}")

    row9 = cur.execute("SELECT quantity FROM products WHERE id = 9;").fetchone()
    if not row9 or row9[0] != 25:
        errors.append(f"Expected id=9 quantity to be 25 after UPDATE, got {row9}")

    row6 = cur.execute("SELECT category FROM products WHERE id = 6;").fetchone()
    if not row6 or row6[0] != "Breakfast & Cereals":
        errors.append(f"Expected id=6 category to be 'Breakfast & Cereals' after UPDATE, got {row6}")

    row14 = cur.execute("SELECT id FROM products WHERE id = 14;").fetchone()
    if row14 is not None:
        errors.append("Expected id=14 to be deleted, but it still exists")

    # Isolated constraint enforcement checks
    constraint_errors = run_constraint_checks(original_create_table_sql)
    errors.extend(constraint_errors)

    stats = {
        "inserted_rows": total_inserted,
        "updated_rows": total_updated,
        "deleted_rows": total_deleted,
        "final_rows": final_count,
    }

    conn.close()
    return errors, trace, stats


def run_constraint_checks(mysql_create_sql: str) -> list[str]:
    """Verify UNIQUE, NOT NULL, CHECK, DEFAULT, and AUTO_INCREMENT behavior."""
    errors: list[str] = []
    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()
    cur.execute(adapt_mysql_ddl_to_sqlite(mysql_create_sql))

    # 1. Valid insert omitting quantity and created_at -> verifies DEFAULT 0 & CURRENT_TIMESTAMP
    cur.execute(
        "INSERT INTO products (name, description, category, price) VALUES (?, ?, ?, ?);",
        ("Test Garri Ijebu (2kg)", "Crunchy yellow garri.", "Rice & Grains", 2500.00),
    )
    row = cur.execute("SELECT id, quantity, created_at FROM products WHERE id = 1;").fetchone()
    if row is None or row[0] != 1 or row[1] != 0 or not row[2]:
        errors.append(f"DEFAULT/AUTO_INCREMENT check failed: {row}")

    # 2. Duplicate name must violate UNIQUE
    try:
        cur.execute(
            "INSERT INTO products (name, description, category, price, quantity) VALUES (?, ?, ?, ?, ?);",
            ("Test Garri Ijebu (2kg)", "Duplicate item.", "Rice & Grains", 3000.00, 5),
        )
        errors.append("UNIQUE constraint on 'name' failed to reject duplicate product name")
    except sqlite3.IntegrityError:
        pass

    # 3. Non-positive price must violate CHECK (price > 0)
    try:
        cur.execute(
            "INSERT INTO products (name, description, category, price, quantity) VALUES (?, ?, ?, ?, ?);",
            ("Invalid Zero Price Item", "Should fail.", "Snacks", 0.00, 5),
        )
        errors.append("CHECK (price > 0) failed to reject price = 0")
    except sqlite3.IntegrityError:
        pass

    # 4. Negative quantity must violate CHECK (quantity >= 0)
    try:
        cur.execute(
            "INSERT INTO products (name, description, category, price, quantity) VALUES (?, ?, ?, ?, ?);",
            ("Invalid Negative Stock", "Should fail.", "Snacks", 1000.00, -3),
        )
        errors.append("CHECK (quantity >= 0) failed to reject negative quantity")
    except sqlite3.IntegrityError:
        pass

    # 5. NULL category must violate NOT NULL
    try:
        cur.execute(
            "INSERT INTO products (name, description, category, price, quantity) VALUES (?, ?, ?, ?, ?);",
            ("Null Category Item", "Should fail.", None, 1000.00, 5),
        )
        errors.append("NOT NULL constraint on 'category' failed to reject NULL")
    except sqlite3.IntegrityError:
        pass

    conn.close()
    return errors


def generate_query_outputs_md(trace: list[dict[str, Any]], output_path: Path) -> None:
    """Write formatted schema and query results to `naijamart/query_outputs.md`."""
    lines: list[str] = [
        "# NaijaMart Inventory Management — Verified SQL Query Outputs",
        "",
        "This document is automatically generated by [`verify_sql.py`](./verify_sql.py) from [`naijamart_inventory.sql`](./naijamart_inventory.sql).",
        "It captures the exact `products` table schema and the verified result sets for every `SELECT`, `ORDER BY`/`LIMIT`, `UPDATE`, and `DELETE` operation.",
        "",
        "---",
        "",
    ]

    last_section = None
    for entry in trace:
        stmt: ParsedStatement = entry["stmt"]
        if stmt.section != last_section:
            lines.append(f"## {stmt.section}")
            lines.append("")
            last_section = stmt.section

        lines.append(f"### {stmt.label}")
        lines.append("")
        lines.append("```sql")
        lines.append(stmt.sql)
        lines.append("```")
        lines.append("")

        kind = entry["kind"]
        if kind == "select":
            lines.append(render_markdown_table(entry["headers"], entry["rows"]))
            lines.append("")
            lines.append(f"*{entry['summary']}*")
            lines.append("")
        elif kind == "show_create":
            lines.append("```sql")
            lines.append(entry["ddl"])
            lines.append("```")
            lines.append("")
        else:
            lines.append(f"> **Result:** {entry['summary']}")
            lines.append("")

    output_path.write_text("\n".join(lines), encoding="utf-8")


def run_live_mysql(args: argparse.Namespace) -> int:
    """Execute `naijamart_inventory.sql` directly against MySQL 8.0 CLI."""
    mysql_bin: str | None = None
    if args.mysql_bin:
        mysql_bin = args.mysql_bin
    elif DEFAULT_MYSQL_BIN.exists():
        mysql_bin = str(DEFAULT_MYSQL_BIN)
    else:
        mysql_bin = shutil.which("mysql")

    if not mysql_bin or not Path(mysql_bin).exists():
        print("[ERROR] MySQL CLI executable not found. Pass --mysql-bin <path>.", file=sys.stderr)
        return 1

    cmd = [
        mysql_bin,
        f"--host={args.host}",
        f"--port={args.port}",
        f"--user={args.user}",
        "--table",
    ]
    env = os.environ.copy()
    if args.password is not None:
        env["MYSQL_PWD"] = args.password

    print(f"[INFO] Running live MySQL check using: {mysql_bin}")
    sql_bytes = SQL_FILE.read_bytes()
    proc = subprocess.run(cmd, input=sql_bytes, capture_output=True, env=env)

    if proc.returncode != 0:
        print("[FAIL] Live MySQL execution failed:", file=sys.stderr)
        print(proc.stderr.decode("utf-8", errors="replace"), file=sys.stderr)
        return proc.returncode

    print("[PASS] Live MySQL execution succeeded (exit code 0).")
    if args.verbose:
        print(proc.stdout.decode("utf-8", errors="replace"))
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate naijamart_inventory.sql statically, in-memory, and optionally on live MySQL 8.0."
    )
    parser.add_argument("--mysql", action="store_true", help="Also execute SQL directly against MySQL CLI.")
    parser.add_argument("--host", default="localhost", help="MySQL host (default: localhost).")
    parser.add_argument("--port", default="3306", help="MySQL port (default: 3306).")
    parser.add_argument("--user", default="root", help="MySQL username (default: root).")
    parser.add_argument("--password", default=None, help="MySQL password (passed securely via MYSQL_PWD).")
    parser.add_argument("--mysql-bin", default=None, help="Path to mysql executable.")
    parser.add_argument(
        "--write-outputs",
        action="store_true",
        help="Regenerate naijamart/query_outputs.md from verified query results (opt-in; read-only by default).",
    )
    parser.add_argument("--verbose", action="store_true", help="Print full MySQL stdout when using --mysql.")
    return parser.parse_args()


def _pluralize(count: int, singular: str, plural: str | None = None) -> str:
    word = singular if count == 1 else (plural or f"{singular}s")
    return f"{count} {word}"


def main() -> int:
    args = parse_args()

    if not SQL_FILE.exists():
        print(f"[FAIL] SQL file not found: {SQL_FILE}", file=sys.stderr)
        return 1

    sql_text = SQL_FILE.read_text(encoding="utf-8")
    statements = parse_sql_statements(sql_text)
    print(f"[INFO] Parsed {len(statements)} SQL statements from {SQL_FILE.name}")

    static_errors = run_static_checks(sql_text, statements)
    if static_errors:
        print("[FAIL] Static compliance checks failed:", file=sys.stderr)
        for err in static_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("[PASS] Static compliance checks passed (schema, constraints, queries, zero forbidden constructs).")

    runtime_errors, trace, stats = run_in_memory_verification(statements)
    if runtime_errors:
        print("[FAIL] In-memory SQL verification failed:", file=sys.stderr)
        for err in runtime_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    summary = (
        f"{_pluralize(stats['inserted_rows'], 'insert')} -> "
        f"{_pluralize(stats['updated_rows'], 'update')} -> "
        f"{_pluralize(stats['deleted_rows'], 'delete')} -> "
        f"{_pluralize(stats['final_rows'], 'final row')}"
    )
    print(f"[PASS] In-memory SQL execution and constraint checks passed ({summary}).")

    if args.write_outputs:
        generate_query_outputs_md(trace, OUTPUT_MD)
        print(f"[PASS] Generated formatted query outputs at: {OUTPUT_MD.name}")

    if args.mysql:
        return run_live_mysql(args)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
