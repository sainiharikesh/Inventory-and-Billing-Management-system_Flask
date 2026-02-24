import tkinter as tk
from tkinter import ttk, messagebox
from database import load_raw_materials, save_raw_material
from database import log_material_consumption
from database import get_connection
from purchase_window import open_purchase_window
import json
from purchase_history_window import open_purchase_history_window


def load_bom():
    with open("bom.json", "r") as f:
        return json.load(f)


def consume_raw_material(product_name, qty):
    """
    BUG-09 FIX: look up product_id and store it in material_consumption rows.
    BUG-17 FIX: replaced bare except with except Exception as e.
    """
    BOM = load_bom()

    if product_name not in BOM:
        return True

    conn = get_connection()
    cur = conn.cursor()

    try:
        required_materials = BOM[product_name]

        # BUG-09 FIX: resolve product_id once
        cur.execute("SELECT id FROM products WHERE name=?", (product_name,))
        product_row = cur.fetchone()
        product_id = product_row[0] if product_row else None

        # 1. Check availability
        for material_name, required in required_materials.items():
            cur.execute(
                "SELECT id, quantity FROM raw_materials WHERE name=?",
                (material_name,)
            )
            row = cur.fetchone()

            if not row:
                conn.rollback()
                return False

            material_id, available_qty = row
            total_required = required * qty

            if available_qty < total_required:
                conn.rollback()
                return False

        # 2. Deduct stock and log
        for material_name, required in required_materials.items():
            cur.execute(
                "SELECT id FROM raw_materials WHERE name=?",
                (material_name,)
            )
            material_id = cur.fetchone()[0]

            total_required = required * qty

            cur.execute("""
                UPDATE raw_materials
                SET quantity = quantity - ?
                WHERE id = ?
            """, (total_required, material_id))

            # BUG-09 FIX: pass product_id so reports can show which product used the material
            cur.execute("""
                INSERT INTO material_consumption
                (material_id, product_id, quantity)
                VALUES (?, ?, ?)
            """, (material_id, product_id, total_required))

        conn.commit()
        return True

    except Exception as e:
        print(f"[consume_raw_material] Error: {e}")
        conn.rollback()
        return False

    finally:
        conn.close()


def open_add_material_window(parent, refresh_callback):
    win = tk.Toplevel(parent)
    win.title("Add New Raw Material")
    win.geometry("350x250")
    win.resizable(True, True)
    win.rowconfigure(1, weight=1)
    win.columnconfigure(0, weight=1)

    ttk.Label(win, text="Add Raw Material",
              font=("Segoe UI", 14, "bold")).pack(pady=10)

    name_var  = tk.StringVar()
    unit_var  = tk.StringVar()
    stock_var = tk.DoubleVar()

    form = ttk.Frame(win)
    form.pack(padx=20, pady=10, fill="x")

    ttk.Label(form, text="Material Name").grid(row=0, column=0, sticky="w")
    ttk.Entry(form, textvariable=name_var).grid(row=0, column=1, pady=5)

    ttk.Label(form, text="Unit").grid(row=1, column=0, sticky="w")
    ttk.Entry(form, textvariable=unit_var).grid(row=1, column=1, pady=5)

    ttk.Label(form, text="Opening Stock").grid(row=2, column=0, sticky="w")
    ttk.Entry(form, textvariable=stock_var).grid(row=2, column=1, pady=5)

    def save_new_material():
        name  = name_var.get().strip()
        unit  = unit_var.get().strip()
        stock = stock_var.get()

        if not name or not unit or stock < 0:
            messagebox.showerror("Error", "Enter valid data")
            return

        # BUG-20 FIX: always load a fresh list from DB before duplicate check
        current_materials = load_raw_materials()
        for m in current_materials:
            if m["name"].lower() == name.lower():
                messagebox.showerror("Error", "Material already exists")
                return

        new_mat = {"name": name, "unit": unit, "stock": stock}
        save_raw_material(new_mat)
        refresh_callback()
        win.destroy()

    ttk.Button(win, text="Save Material", command=save_new_material).pack(pady=15)


def open_consumption_report(root):
    """
    BUG-05 FIX: JOIN raw_materials and products to get names instead of
                querying non-existent 'material' and 'product' text columns.
    """
    win = tk.Toplevel(root)
    win.title("Raw Material Consumption Report")
    win.geometry("800x450")
    win.resizable(True, True)
    win.rowconfigure(1, weight=1)
    win.columnconfigure(0, weight=1)

    ttk.Label(
        win,
        text="Raw Material Consumption Report",
        font=("Segoe UI", 16, "bold")
    ).pack(pady=10)

    cols = ("Date", "Material", "Product", "Quantity")
    table = ttk.Treeview(win, columns=cols, show="headings", height=15)

    for c in cols:
        table.heading(c, text=c)
        table.column(c, width=180, anchor="center")

    table.pack(fill="both", expand=True, padx=10, pady=10)

    conn = get_connection()
    cur  = conn.cursor()

    # BUG-05 FIX: join to get human-readable names
    cur.execute("""
        SELECT
            mc.consumed_at,
            r.name                      AS material_name,
            COALESCE(p.name, 'N/A')     AS product_name,
            mc.quantity
        FROM material_consumption mc
        JOIN  raw_materials r  ON mc.material_id = r.id
        LEFT JOIN products  p  ON mc.product_id  = p.id
        ORDER BY mc.consumed_at DESC
    """)
    rows = cur.fetchall()
    conn.close()

    for r in rows:
        table.insert("", tk.END, values=r)


def open_raw_material_window(root):
    win = tk.Toplevel(root)
    win.title("Raw Material Inventory")
    win.geometry("700x500")
    win.resizable(True, True)

    win.rowconfigure(1, weight=1)
    win.columnconfigure(0, weight=1)

    ttk.Label(
        win,
        text="Notebook Raw Material Inventory",
        font=("Segoe UI", 16, "bold")
    ).grid(row=0, column=0, pady=10)

    cols = ("Material", "Unit", "Stock")
    table = ttk.Treeview(win, columns=cols, show="headings")

    for c in cols:
        table.heading(c, text=c)
        table.column(c, anchor="center")

    table.grid(row=1, column=0, sticky="nsew", padx=10)

    scrollbar = ttk.Scrollbar(win, orient="vertical", command=table.yview)
    table.configure(yscroll=scrollbar.set)
    scrollbar.grid(row=1, column=1, sticky="ns")

    def refresh():
        table.delete(*table.get_children())
        # BUG-20 FIX: always fetch fresh data from DB
        materials = load_raw_materials()
        names = []
        for m in materials:
            table.insert("", tk.END, values=(m["name"], m["unit"], round(m["stock"], 2)))
            names.append(m["name"])

        material_combo["values"] = names
        if names:
            material_combo.current(0)

    control = ttk.Frame(win)
    control.grid(row=2, column=0, sticky="ew", padx=10, pady=10)
    control.columnconfigure(5, weight=1)

    name_var = tk.StringVar()
    qty_var  = tk.DoubleVar()

    ttk.Label(control, text="Material").grid(row=0, column=0, padx=5)

    material_combo = ttk.Combobox(control, textvariable=name_var, state="readonly", width=22)
    material_combo.grid(row=0, column=1, padx=5)

    ttk.Label(control, text="Qty Change").grid(row=0, column=2, padx=5)
    ttk.Entry(control, textvariable=qty_var, width=10).grid(row=0, column=3, padx=5)

    ttk.Button(control, text="Add Purchase",
               command=lambda: open_purchase_window(root, refresh)).grid(row=0, column=4, padx=10)

    ttk.Button(control, text="Purchase History",
               command=lambda: open_purchase_history_window(root)).grid(row=0, column=5, padx=10)

    refresh()
