import tkinter as tk
from tkinter import ttk
from database import get_purchase_history


def open_purchase_history_window(root):
    """BUG-16 FIX: return window reference so callers can wait on it if needed."""
    window = tk.Toplevel(root)
    window.title("Purchase History")
    window.geometry("900x400")

    columns = ("Date", "Material", "Quantity", "Cost/Unit", "Total Cost", "Vendor")

    tree = ttk.Treeview(window, columns=columns, show="headings")

    for col in columns:
        tree.heading(col, text=col)
        tree.column(col, width=130)

    tree.pack(fill="both", expand=True)

    purchases = get_purchase_history()

    for row in purchases:
        tree.insert("", "end", values=row)

    return window
