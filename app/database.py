"""
database.py  –  single source of truth for all DB access
(Adapted from tkinter version for Flask)
"""

import sqlite3
import shutil
import os
import json
from datetime import datetime

DB_NAME = os.path.join(os.path.dirname(__file__), "inventory.db")


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_raw_material_tables(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS raw_materials (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT UNIQUE NOT NULL,
            unit          TEXT NOT NULL,
            quantity      REAL DEFAULT 0,
            cost_per_unit REAL DEFAULT 0,
            min_stock     REAL DEFAULT 0
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS raw_material_purchases (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            material_id   INTEGER NOT NULL,
            quantity      REAL,
            cost_per_unit REAL,
            total_cost    REAL,
            vendor        TEXT,
            purchase_date TEXT,
            FOREIGN KEY (material_id) REFERENCES raw_materials(id)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS suppliers (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            name    TEXT UNIQUE NOT NULL,
            phone   TEXT,
            address TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            expense_name TEXT,
            amount       REAL,
            date         TEXT
        )
    """)


def create_product_tables(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id    INTEGER PRIMARY KEY AUTOINCREMENT,
            name  TEXT UNIQUE,
            price REAL,
            stock INTEGER
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS material_consumption (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            material_id INTEGER NOT NULL,
            product_id  INTEGER,
            quantity    REAL,
            consumed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (material_id) REFERENCES raw_materials(id),
            FOREIGN KEY (product_id)  REFERENCES products(id)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS production_history (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            product_name TEXT,
            quantity     INTEGER,
            cost         REAL DEFAULT 0,
            date         TEXT
        )
    """)


def create_bill_tables(cur):
    cur.execute("""
        CREATE TABLE IF NOT EXISTS bills (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            bill_number   TEXT UNIQUE,
            customer_name TEXT,
            phone         TEXT,
            date          TEXT,
            total_amount  REAL,
            status        TEXT DEFAULT 'ACTIVE'
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS bill_items (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            bill_id      INTEGER NOT NULL,
            product_name TEXT,
            quantity     REAL,
            price        REAL,
            total        REAL,
            FOREIGN KEY (bill_id) REFERENCES bills(id)
        )
    """)


def migrate_db():
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("PRAGMA table_info(bills)")
    if "status" not in [r[1] for r in cur.fetchall()]:
        cur.execute("ALTER TABLE bills ADD COLUMN status TEXT DEFAULT 'ACTIVE'")
    cur.execute("PRAGMA table_info(production_history)")
    if "cost" not in [r[1] for r in cur.fetchall()]:
        cur.execute("ALTER TABLE production_history ADD COLUMN cost REAL DEFAULT 0")
    conn.commit()
    conn.close()


def init_db():
    conn = get_connection()
    cur  = conn.cursor()
    create_raw_material_tables(cur)
    create_product_tables(cur)
    create_bill_tables(cur)
    conn.commit()
    conn.close()
    migrate_db()


def backup_db():
    ts  = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = os.path.join(os.path.dirname(__file__), f"inventory_backup_{ts}.db")
    shutil.copy2(DB_NAME, dst)
    return dst


# ── PRODUCTS ──────────────────────────────────────────────────────────────────

def load_products():
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("SELECT name, price, stock FROM products ORDER BY name")
    rows = cur.fetchall()
    conn.close()
    return [{"name": r[0], "price": r[1], "stock": r[2]} for r in rows]


def save_product(product):
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("""
        INSERT INTO products (name, price, stock)
        VALUES (?, ?, ?)
        ON CONFLICT(name) DO UPDATE SET
            price = excluded.price,
            stock = excluded.stock
    """, (product["name"], product["price"], product["stock"]))
    conn.commit()
    conn.close()


def delete_product(name):
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("DELETE FROM products WHERE name = ?", (name,))
    conn.commit()
    conn.close()


def update_product_price(name, new_price):
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("UPDATE products SET price = ? WHERE name = ?", (new_price, name))
    conn.commit()
    conn.close()


# ── RAW MATERIALS ─────────────────────────────────────────────────────────────

def load_raw_materials():
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("""
        SELECT id, name, quantity, unit, cost_per_unit, min_stock
        FROM raw_materials ORDER BY name
    """)
    rows = cur.fetchall()
    conn.close()
    return [
        {"id": r[0], "name": r[1], "stock": r[2],
         "unit": r[3], "cost_per_unit": r[4], "min_stock": r[5]}
        for r in rows
    ]


def save_raw_material(material):
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("""
        INSERT INTO raw_materials (name, unit, quantity, cost_per_unit, min_stock)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(name) DO UPDATE SET
            unit          = excluded.unit,
            quantity      = excluded.quantity,
            cost_per_unit = excluded.cost_per_unit,
            min_stock     = excluded.min_stock
    """, (
        material["name"], material["unit"],
        material.get("stock", 0), material.get("cost_per_unit", 0),
        material.get("min_stock", 5),
    ))
    conn.commit()
    conn.close()


def get_low_stock_materials():
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("""
        SELECT name, quantity, unit, min_stock
        FROM raw_materials
        WHERE quantity < min_stock
        ORDER BY name
    """)
    rows = cur.fetchall()
    conn.close()
    return rows


def add_purchase(material_id, quantity, cost_per_unit, vendor):
    total_cost = quantity * cost_per_unit
    purchase_date = datetime.now().strftime("%Y-%m-%d")
    conn = get_connection()
    cur  = conn.cursor()

    # Weighted-average cost (BUG-18 fix: calculate before update)
    cur.execute("SELECT quantity, cost_per_unit FROM raw_materials WHERE id = ?", (material_id,))
    row = cur.fetchone()
    if row:
        old_qty, old_cpu = row
        new_qty  = old_qty + quantity
        new_cpu  = ((old_qty * old_cpu) + (quantity * cost_per_unit)) / new_qty if new_qty > 0 else cost_per_unit
        cur.execute("""
            UPDATE raw_materials
            SET quantity = ?, cost_per_unit = ?
            WHERE id = ?
        """, (new_qty, new_cpu, material_id))

    cur.execute("""
        INSERT INTO raw_material_purchases
        (material_id, quantity, cost_per_unit, total_cost, vendor, purchase_date)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (material_id, quantity, cost_per_unit, total_cost, vendor, purchase_date))

    conn.commit()
    conn.close()


def get_purchase_history():
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("""
        SELECT p.purchase_date, r.name, p.quantity, p.cost_per_unit,
               p.total_cost, COALESCE(p.vendor, '')
        FROM raw_material_purchases p
        JOIN raw_materials r ON p.material_id = r.id
        ORDER BY p.purchase_date DESC
    """)
    rows = cur.fetchall()
    conn.close()
    return rows


def log_material_consumption(material_id, product_id, qty):
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("""
        INSERT INTO material_consumption
        (material_id, product_id, quantity, consumed_at)
        VALUES (?, ?, ?, datetime('now'))
    """, (material_id, product_id, qty))
    conn.commit()
    conn.close()


# ── BILLS ─────────────────────────────────────────────────────────────────────

def save_bill(bill_number, customer_name, phone, items, grand_total):
    conn = get_connection()
    cur  = conn.cursor()
    date = datetime.now().strftime("%Y-%m-%d")
    cur.execute("""
        INSERT INTO bills
        (bill_number, customer_name, phone, date, total_amount, status)
        VALUES (?, ?, ?, ?, ?, 'ACTIVE')
    """, (bill_number, customer_name, phone, date, grand_total))
    bill_id = cur.lastrowid
    for item in items:
        cur.execute("""
            INSERT INTO bill_items (bill_id, product_name, price, quantity, total)
            VALUES (?, ?, ?, ?, ?)
        """, (bill_id, item[0], item[1], item[2], item[3]))
    conn.commit()
    conn.close()


def cancel_bill_by_number(bill_number):
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("SELECT id, status FROM bills WHERE bill_number = ?", (bill_number,))
    row = cur.fetchone()
    if not row or row[1] == "CANCELLED":
        conn.close()
        return False
    bill_id = row[0]
    cur.execute("SELECT product_name, quantity FROM bill_items WHERE bill_id = ?", (bill_id,))
    items = cur.fetchall()
    for product_name, qty in items:
        cur.execute("UPDATE products SET stock = stock + ? WHERE name = ?", (qty, product_name))
    cur.execute("UPDATE bills SET status = 'CANCELLED' WHERE id = ?", (bill_id,))
    conn.commit()
    conn.close()
    return True


def search_bills_by_date(search_date):
    conn   = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT bill_number, customer_name, phone, date, total_amount, status
        FROM bills WHERE date LIKE ?
        ORDER BY date DESC
    """, (search_date + "%",))
    results = cursor.fetchall()
    conn.close()
    return results


def get_monthly_summary(month):
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("""
        SELECT COUNT(*), SUM(total_amount) FROM bills
        WHERE date LIKE ? AND status = 'ACTIVE'
    """, (month + "%",))
    result = cur.fetchone()
    conn.close()
    return result if result else (0, 0)


def get_daily_summary(today):
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("""
        SELECT COALESCE(SUM(total_amount), 0) FROM bills
        WHERE date LIKE ? AND status = 'ACTIVE'
    """, (today + "%",))
    sales = cur.fetchone()[0]
    cur.execute("""
        SELECT COALESCE(SUM(total_cost), 0) FROM raw_material_purchases
        WHERE purchase_date LIKE ?
    """, (today + "%",))
    purchases = cur.fetchone()[0]
    cur.execute("""
        SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE date LIKE ?
    """, (today + "%",))
    expenses = cur.fetchone()[0]
    conn.close()
    return sales, purchases, expenses, sales - purchases - expenses


# ── EXPENSES ──────────────────────────────────────────────────────────────────

def add_expense(name, amount, date):
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("INSERT INTO expenses (expense_name, amount, date) VALUES (?, ?, ?)",
                (name, amount, date))
    conn.commit()
    conn.close()


def get_expenses_by_date(date):
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("""
        SELECT id, expense_name, amount, date FROM expenses
        WHERE date = ? ORDER BY id DESC
    """, (date,))
    rows = cur.fetchall()
    conn.close()
    return rows


def get_expenses_by_date_range(start_date, end_date):
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("""
        SELECT id, expense_name, amount, date FROM expenses
        WHERE date BETWEEN ? AND ? ORDER BY date ASC
    """, (start_date, end_date))
    rows = cur.fetchall()
    conn.close()
    return rows


# ── PRODUCTION ────────────────────────────────────────────────────────────────

def save_production_history(product_name, quantity, cost=0):
    conn = get_connection()
    cur  = conn.cursor()
    date = datetime.now().strftime("%Y-%m-%d")
    cur.execute("""
        INSERT INTO production_history (product_name, quantity, cost, date)
        VALUES (?, ?, ?, ?)
    """, (product_name, quantity, cost, date))
    conn.commit()
    conn.close()


def get_production_history(start_date, end_date):
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("""
        SELECT product_name, quantity, cost, date FROM production_history
        WHERE date BETWEEN ? AND ? ORDER BY date ASC
    """, (start_date, end_date))
    rows = cur.fetchall()
    conn.close()
    return rows


def get_consumption_report():
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("""
        SELECT mc.consumed_at, r.name AS material_name,
               COALESCE(p.name, 'N/A') AS product_name, mc.quantity
        FROM material_consumption mc
        JOIN  raw_materials r ON mc.material_id = r.id
        LEFT JOIN products  p ON mc.product_id  = p.id
        ORDER BY mc.consumed_at DESC
    """)
    rows = cur.fetchall()
    conn.close()
    return rows


# ── DEFAULT DATA LOADERS ──────────────────────────────────────────────────────

def load_default_materials_from_json():
    path = os.path.join(os.path.dirname(__file__), "default_materials.json")
    if not os.path.exists(path):
        return
    with open(path, "r") as f:
        materials = json.load(f)
    conn = get_connection()
    cur  = conn.cursor()
    for mat in materials:
        cur.execute("""
            INSERT OR IGNORE INTO raw_materials
            (name, unit, quantity, cost_per_unit, min_stock)
            VALUES (?, ?, ?, ?, ?)
        """, (mat["name"], mat["unit"], mat.get("quantity", 0),
              mat.get("cost_per_unit", 0), mat.get("min_stock", 5)))
    conn.commit()
    conn.close()


def load_default_products_from_json():
    path = os.path.join(os.path.dirname(__file__), "default_products.json")
    if not os.path.exists(path):
        return
    conn = get_connection()
    cur  = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM products")
    if cur.fetchone()[0] > 0:
        conn.close()
        return
    with open(path, "r") as f:
        products = json.load(f)
    for p in products:
        cur.execute("""
            INSERT OR IGNORE INTO products (name, price, stock)
            VALUES (?, ?, ?)
        """, (p["name"], p["price"], p["stock"]))
    conn.commit()
    conn.close()
