"""
production.py – production / BOM logic (Flask version)
"""

import json
import os
from database import get_connection, save_production_history


def load_bom():
    path = os.path.join(os.path.dirname(__file__), "bom.json")
    try:
        with open(path, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def consume_raw_material(product_name, qty):
    """
    Returns (True, material_cost, None) on success.
    Returns (False, 0, error_message) on failure.
    """
    BOM = load_bom()
    if product_name not in BOM:
        return True, 0, None

    conn = get_connection()
    cur  = conn.cursor()
    try:
        recipe = BOM[product_name]

        cur.execute("SELECT id FROM products WHERE name = ?", (product_name,))
        prow       = cur.fetchone()
        product_id = prow[0] if prow else None

        # Check availability
        for mat_name, required_per_unit in recipe.items():
            cur.execute("SELECT id, quantity FROM raw_materials WHERE name = ?", (mat_name,))
            row = cur.fetchone()
            if not row:
                conn.close()
                return False, 0, f"Material not found: {mat_name}"
            _mat_id, available = row
            total_needed = required_per_unit * qty
            if available < total_needed:
                conn.close()
                return False, 0, f"Need {total_needed} of '{mat_name}' but only {available:.2f} available."

        # Deduct & log
        material_cost = 0.0
        for mat_name, required_per_unit in recipe.items():
            cur.execute("SELECT id, cost_per_unit FROM raw_materials WHERE name = ?", (mat_name,))
            row          = cur.fetchone()
            material_id  = row[0]
            cpu          = row[1] or 0
            total_needed = required_per_unit * qty

            cur.execute("UPDATE raw_materials SET quantity = quantity - ? WHERE id = ?",
                        (total_needed, material_id))
            cur.execute("""
                INSERT INTO material_consumption
                (material_id, product_id, quantity, consumed_at)
                VALUES (?, ?, ?, datetime('now'))
            """, (material_id, product_id, total_needed))
            material_cost += total_needed * cpu

        conn.commit()
        return True, round(material_cost, 4), None

    except Exception as e:
        conn.rollback()
        return False, 0, str(e)
    finally:
        conn.close()
