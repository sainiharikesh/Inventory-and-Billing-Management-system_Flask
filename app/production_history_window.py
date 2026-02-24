"""
production_history_window.py
Calendar date pickers replace manual text entry for the date-range filter.
"""

import tkinter as tk
from tkinter import ttk
from database import get_connection
from date_picker import DatePickerEntry


def open_stock_history_window():
    win = tk.Toplevel()
    win.title("Stock & Production History")
    win.geometry("960x640")

    # ── Current product stock ─────────────────────────────────────────────
    tk.Label(win, text="Current Product Stock",
             font=("Arial", 14, "bold")).pack(pady=5)

    stock_tree = ttk.Treeview(
        win, columns=("Product", "Price", "Stock"), show="headings"
    )
    stock_tree.heading("Product", text="Product")
    stock_tree.heading("Price",   text="Price (₹)")
    stock_tree.heading("Stock",   text="Available Stock")
    stock_tree.pack(fill="x", padx=10)

    def load_stock():
        stock_tree.delete(*stock_tree.get_children())
        conn = get_connection()
        cur  = conn.cursor()
        cur.execute("SELECT name, price, stock FROM products ORDER BY name")
        for row in cur.fetchall():
            stock_tree.insert("", "end", values=row)
        conn.close()

    load_stock()

    # ── Production history ────────────────────────────────────────────────
    tk.Label(win, text="Production History (Date Range)",
             font=("Arial", 14, "bold")).pack(pady=10)

    # Date-range picker row
    filter_frame = tk.Frame(win)
    filter_frame.pack()

    tk.Label(filter_frame, text="From:").grid(row=0, column=0, padx=6, pady=4, sticky="e")
    start_picker = DatePickerEntry(filter_frame)
    start_picker.grid(row=0, column=1, padx=4)

    tk.Label(filter_frame, text="To:").grid(row=0, column=2, padx=6, pady=4, sticky="e")
    end_picker = DatePickerEntry(filter_frame)
    end_picker.grid(row=0, column=3, padx=4)

    history_tree = ttk.Treeview(
        win,
        columns=("Product", "Qty", "Material Cost (₹)", "Date"),
        show="headings"
    )
    history_tree.heading("Product",           text="Product")
    history_tree.heading("Qty",               text="Quantity")
    history_tree.heading("Material Cost (₹)", text="Material Cost (₹)")
    history_tree.heading("Date",              text="Date")
    history_tree.pack(fill="both", expand=True, padx=10, pady=10)

    summary_label = tk.Label(win, text="Total Produced: 0  |  Total Cost: ₹0",
                             font=("Arial", 12, "bold"))
    summary_label.pack()

    def search_history():
        history_tree.delete(*history_tree.get_children())
        start_date = start_picker.get()
        end_date   = end_picker.get()

        conn = get_connection()
        cur  = conn.cursor()
        cur.execute("""
            SELECT product_name, quantity, cost, date
            FROM production_history
            WHERE date BETWEEN ? AND ?
            ORDER BY date ASC
        """, (start_date, end_date))
        rows = cur.fetchall()
        conn.close()

        total_qty  = 0
        total_cost = 0.0
        for row in rows:
            history_tree.insert("", "end", values=row)
            total_qty  += row[1]
            total_cost += (row[2] or 0)

        summary_label.config(
            text=f"Total Produced: {total_qty}  |  "
                 f"Total Material Cost: ₹{total_cost:,.2f}"
        )

    tk.Button(
        filter_frame, text="Search", bg="green", fg="white",
        command=search_history
    ).grid(row=0, column=4, padx=10)

    tk.Button(
        win, text="🔄 Refresh Stock",
        command=load_stock
    ).pack(pady=5)
