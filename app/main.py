import tkinter as tk
import uuid
from tkinter import ttk, messagebox
from openpyxl import Workbook
from datetime import datetime
from stock_window import open_stock_window

# BUG-12 FIX: call init_db only ONCE at startup
from database import init_db, get_daily_summary
init_db()

from raw_material import open_raw_material_window
from raw_material import consume_raw_material
from database import (
    load_products, save_product, delete_product,
    cancel_bill_by_number, save_bill,
    load_default_materials_from_json, load_default_products_from_json
)
from production import open_production_window
from invoice import generate_invoice
from database import search_bills_by_date, get_monthly_summary
from tkcalendar import DateEntry
from expense_window import open_expense_window
from production_history_window import open_stock_history_window


bill_items = []   # each entry: [name, price, qty, total]

root = tk.Tk()
root.configure(bg="#f4f6f9")

header = tk.Frame(root, bg="#2c3e50", height=60)
header.pack(fill="x")
header.pack_propagate(False)

tk.Label(header, text="Notebook Billing & Inventory System",
         bg="#2c3e50", fg="white", font=("Segoe UI", 18, "bold")).pack(side="left", padx=20)
tk.Label(header, text="Developed by Harikesh",
         bg="#2c3e50", fg="white", font=("Segoe UI", 10)).pack(side="right", padx=20)

root.state("zoomed")
root.rowconfigure(0, weight=1)
root.columnconfigure(0, weight=1)

total_var   = tk.IntVar()
qty_var     = tk.IntVar()
bill_no_var = tk.StringVar()


def _new_bill_number():
    """BUG-13 FIX: one function generates the bill number used by UI, Excel and DB."""
    bill_no_var.set(str(uuid.uuid4())[:8].upper())

_new_bill_number()


def update_list(event=None):
    if not listbox.winfo_exists():
        return
    search = search_var.get().lower()
    listbox.delete(0, tk.END)
    for p in load_products():
        if search in p["name"].lower():
            listbox.insert(tk.END, p["name"])


def calculate_total():
    total_var.set(sum(item[3] for item in bill_items))


def print_invoice():
    if not bill_items:
        messagebox.showwarning("Warning", "Bill is empty")
        return
    filename = generate_invoice(bill_no_var.get(), customer_name_var.get(),
                                customer_phone_var.get(), bill_items, total_var.get())
    messagebox.showinfo("Invoice Generated", f"Saved as {filename}")


def save_excel():
    if not bill_items:
        messagebox.showwarning("Warning", "Bill is empty")
        return
    if not customer_name_var.get().strip():
        messagebox.showwarning("Warning", "Enter customer name")
        return
    if not customer_phone_var.get().strip():
        messagebox.showwarning("Warning", "Enter phone number")
        return

    bill_number = bill_no_var.get()   # BUG-13 FIX: same number as shown in UI
    save_bill(bill_number, customer_name_var.get(), customer_phone_var.get(),
              bill_items, total_var.get())

    wb = Workbook()
    ws = wb.active
    ws.title = "Bill"
    ws.append(["Bill Number", bill_number])
    ws.append(["Customer Name", customer_name_var.get()])
    ws.append(["Phone Number", customer_phone_var.get()])
    ws.append(["Date", datetime.now().strftime("%d-%m-%Y %H:%M")])
    ws.append([])
    ws.append(["Item", "Price", "Qty", "Total"])
    for item in bill_items:
        ws.append(item)
    ws.append([])
    ws.append(["Grand Total", "", "", total_var.get()])
    wb.save(f"Bill_{bill_number}.xlsx")
    messagebox.showinfo("Saved", f"Bill Saved\nBill No: {bill_number}")


def clear_bill():
    """BUG-06 FIX: restore stock for every item before clearing."""
    if bill_items:
        products = load_products()
        for name, price, qty, total in bill_items:
            for p in products:
                if p["name"] == name:
                    p["stock"] += qty
                    save_product(p)
                    break
    bill_items.clear()
    bill_table.delete(*bill_table.get_children())
    total_var.set(0)
    customer_name_var.set("")
    customer_phone_var.set("")
    _new_bill_number()   # BUG-13 FIX: fresh number for next bill
    update_list()


def add_item():
    """BUG-15 FIX: no undefined 'products' global."""
    name  = new_name_var.get().strip()
    price = new_price_var.get()
    stock = new_stock_var.get()
    if not name or price <= 0 or stock < 0:
        messagebox.showwarning("Warning", "Enter valid item details")
        return
    save_product({"name": name, "price": price, "stock": stock})
    new_name_var.set("")
    new_price_var.set(0)
    new_stock_var.set(0)
    update_list()
    messagebox.showinfo("Success", "Item added successfully")


def delete_item():
    """BUG-08 FIX: call delete_product() to persist deletion."""
    sel = listbox.curselection()
    if not sel:
        messagebox.showwarning("Warning", "Select an item to delete")
        return
    name = listbox.get(sel[0])
    if not messagebox.askyesno("Confirm", f"Delete '{name}'?"):
        return
    delete_product(name)   # BUG-08 FIX
    update_list()
    price_var.set(0)
    messagebox.showinfo("Deleted", "Item deleted successfully")


def show_price(event):
    sel = listbox.curselection()
    if not sel:
        return
    name = listbox.get(sel[0])
    for p in load_products():
        if p["name"] == name:
            price_var.set(p["price"])
            stock_var.set(p["stock"])
            edit_stock_var.set(p["stock"])
            break


def add_to_bill():
    sel = listbox.curselection()
    if not sel:
        messagebox.showwarning("Warning", "Select a product")
        return
    qty = qty_var.get()
    if qty <= 0:
        messagebox.showwarning("Warning", "Enter valid quantity")
        return
    name = listbox.get(sel[0])
    for p in load_products():
        if p["name"] == name:
            if qty > p["stock"]:
                messagebox.showerror("Stock Error", f"Only {p['stock']} items available")
                return
            price = p["price"]
            total = price * qty
            p["stock"] -= qty
            save_product(p)
            stock_var.set(p["stock"])
            break
    bill_items.append([name, price, qty, total])
    tag = "even" if len(bill_items) % 2 == 0 else "odd"
    bill_table.insert("", tk.END, values=(name, price, qty, total), tags=(tag,))
    calculate_total()


def update_stock():
    """BUG-10 FIX: save_product inside the matching block, before break."""
    sel = listbox.curselection()
    if not sel:
        messagebox.showwarning("Warning", "Select an item")
        return
    new_stock = edit_stock_var.get()
    if new_stock < 0:
        messagebox.showwarning("Warning", "Stock cannot be negative")
        return
    name = listbox.get(sel[0])
    for p in load_products():
        if p["name"] == name:
            p["stock"] = new_stock
            stock_var.set(new_stock)
            save_product(p)   # BUG-10 FIX: inside block
            break
    messagebox.showinfo("Success", "Stock updated successfully")


def refresh_products():
    update_list()
    price_var.set(0)
    stock_var.set(0)


def open_production_and_refresh():
    win = open_production_window(root)
    root.wait_window(win)
    refresh_products()


def cancel_bill_window():
    win = tk.Toplevel(root)
    win.title("Cancel Bill")
    win.geometry("300x150")
    bill_var = tk.StringVar()
    tk.Label(win, text="Enter Bill Number").pack(pady=10)
    tk.Entry(win, textvariable=bill_var).pack()
    def cancel():
        bill_no = bill_var.get().strip()
        if not bill_no:
            messagebox.showwarning("Error", "Enter Bill Number")
            return
        if cancel_bill_by_number(bill_no):
            messagebox.showinfo("Success", "Bill Cancelled & Stock Restored")
            refresh_products()
            win.destroy()
        else:
            messagebox.showerror("Error", "Invalid or Already Cancelled Bill")
    tk.Button(win, text="Cancel Bill", command=cancel).pack(pady=10)


def sidebar_button(text, command):
    return tk.Button(leftmost, text=text, command=command,
                     bg="#34495e", fg="white",
                     activebackground="#1abc9c", activeforeground="white",
                     bd=0, font=("Segoe UI", 11), anchor="w", padx=15)


def action_button(parent, text, color, command):
    return tk.Button(parent, text=text, command=command,
                     bg=color, fg="white", font=("Segoe UI", 11, "bold"), bd=0, height=1)


def open_date_search_window():
    win = tk.Toplevel(root)
    win.title("Search Bills by Date")
    win.geometry("850x500")
    win.resizable(True, True)
    filtered_data = []
    top_frame = tk.Frame(win)
    top_frame.pack(fill="x", pady=10)
    tk.Label(top_frame, text="Select Date:").pack(side="left", padx=5)
    date_entry = DateEntry(top_frame, width=15, date_pattern="yyyy-mm-dd")
    date_entry.pack(side="left", padx=5)
    # BUG-11 FIX: 6 columns to match 6-column query
    table = ttk.Treeview(win,
                         columns=("Bill No", "Customer", "Phone", "Date", "Total", "Status"),
                         show="headings")
    table.pack(fill="both", expand=True, padx=10, pady=10)
    for col in table["columns"]:
        table.heading(col, text=col)
        table.column(col, anchor="center")
    def search():
        table.delete(*table.get_children())
        filtered_data.clear()
        for row in search_bills_by_date(date_entry.get()):
            table.insert("", "end", values=row)
            filtered_data.append(row)
    def export_excel():
        if not filtered_data:
            messagebox.showwarning("Warning", "No data to export")
            return
        wb = Workbook()
        ws = wb.active
        ws.title = "Filtered Bills"
        ws.append(["Bill No", "Customer", "Phone", "Date", "Total", "Status"])
        for row in filtered_data:
            ws.append(row)
        filename = f"Filtered_Bills_{date_entry.get()}.xlsx"
        wb.save(filename)
        messagebox.showinfo("Success", f"Exported as {filename}")
    tk.Button(top_frame, text="Search",          command=search).pack(side="left", padx=5)
    tk.Button(top_frame, text="Export to Excel", command=export_excel).pack(side="left", padx=10)


def open_monthly_summary():
    win = tk.Toplevel(root)
    win.title("Monthly Sales Summary")
    win.geometry("400x250")
    tk.Label(win, text="Select Any Date From Month", font=("Arial", 14, "bold")).pack(pady=10)
    month_entry = DateEntry(win, width=15, date_pattern="yyyy-mm-dd")
    month_entry.pack(pady=10)
    result_label = tk.Label(win, text="", font=("Arial", 12))
    result_label.pack(pady=10)
    def show_summary():
        selected_month = month_entry.get_date().strftime("%Y-%m")
        count, total = get_monthly_summary(selected_month)
        if total is None:
            total = 0
        result_label.config(text=f"Total Bills: {count}\nTotal Sales: Rs {total:,.2f}")
    tk.Button(win, text="Show Summary", command=show_summary).pack(pady=10)


def show_today_summary():
    today = datetime.now().strftime("%Y-%m-%d")
    sales, purchases, expenses, profit = get_daily_summary(today)
    w = tk.Toplevel()
    w.title("Today's Summary")
    tk.Label(w, text=f"Date: {today}").pack(pady=5)
    tk.Label(w, text=f"Total Sales: Rs {sales}").pack()
    tk.Label(w, text=f"Total Purchases: Rs {purchases}").pack()
    tk.Label(w, text=f"Other Expenses: Rs {expenses}").pack()
    tk.Label(w, text="------------------------").pack()
    tk.Label(w, text=f"Net Profit: Rs {profit}", font=("Arial", 12, "bold")).pack(pady=5)


# BUG-12 FIX: no second init_db() call here
load_default_materials_from_json()
load_default_products_from_json()

tk.Label(root, text="Notebook Billing & Inventory System",
         font=("Arial", 20, "bold")).pack(pady=10)

main_frame = tk.Frame(root)
main_frame.pack(fill="both", expand=True, padx=10, pady=10)
main_frame.columnconfigure(0, weight=0)
main_frame.columnconfigure(1, weight=2)
main_frame.columnconfigure(2, weight=1)
main_frame.columnconfigure(3, weight=3)
main_frame.rowconfigure(0, weight=1)

stock_var      = tk.IntVar()
edit_stock_var = tk.IntVar()
customer_name_var  = tk.StringVar()
customer_phone_var = tk.StringVar()
new_name_var   = tk.StringVar()
new_price_var  = tk.IntVar()
new_stock_var  = tk.IntVar()
price_var      = tk.IntVar()

# Side Menu
leftmost = tk.Frame(main_frame, bg="#34495e", width=180)
leftmost.grid(row=0, column=0, sticky="ns", padx=5, pady=5)
leftmost.grid_propagate(False)
leftmost.columnconfigure(0, weight=1)

sidebar_button("View Stock",                  lambda: open_stock_window(root)).pack(fill="x", pady=5)
sidebar_button("Raw Materials",               lambda: open_raw_material_window(root)).pack(fill="x", pady=5)
sidebar_button("Production",                  open_production_and_refresh).pack(fill="x", pady=5)
sidebar_button("Search Bills by Date",        open_date_search_window).pack(fill="x", pady=5)
sidebar_button("Monthly Summary",             open_monthly_summary).pack(fill="x", pady=5)
sidebar_button("Today's Profit",              show_today_summary).pack(fill="x", pady=5)
sidebar_button("Other Expenses",              open_expense_window).pack(fill="x", pady=5)
sidebar_button("Production History",          open_stock_history_window).pack(fill="x", pady=5)

# Left (Products)
left = tk.Frame(main_frame, bg="white", bd=1, relief="solid")
left.grid(row=0, column=1, sticky="nsew", padx=10, pady=5)
left.rowconfigure(2, weight=1)
left.columnconfigure(0, weight=1)

row = 0
tk.Label(left, text="Search Product").grid(row=row, column=0, sticky="w"); row += 1
search_var = tk.StringVar()
search_entry = tk.Entry(left, textvariable=search_var, font=("Arial", 12))
search_entry.grid(row=row, column=0, sticky="ew", pady=5)
search_entry.bind("<KeyRelease>", update_list); row += 1

listbox = tk.Listbox(left, font=("Arial", 11))
listbox.grid(row=row, column=0, sticky="nsew", pady=5)
listbox.bind("<<ListboxSelect>>", show_price); row += 1

item_controls = tk.LabelFrame(left, text="Manage Products", padx=5, pady=5)
item_controls.grid(row=row, column=0, sticky="ew", pady=10)
item_controls.columnconfigure(0, weight=1)

r = 0
ttk.Label(item_controls, text="Add New Item").grid(row=r, column=0, sticky="w"); r += 1
ttk.Entry(item_controls, textvariable=new_name_var).grid(row=r,  column=0, sticky="ew", pady=2); r += 1
ttk.Entry(item_controls, textvariable=new_price_var).grid(row=r, column=0, sticky="ew", pady=2); r += 1
ttk.Entry(item_controls, textvariable=new_stock_var).grid(row=r, column=0, sticky="ew", pady=2); r += 1
ttk.Button(item_controls, text="Add Item",            command=add_item).grid(row=r, column=0, sticky="ew", pady=5); r += 1
ttk.Button(item_controls, text="Delete Selected Item", command=delete_item).grid(row=r, column=0, sticky="ew", pady=2); r += 1
ttk.Label(item_controls, text="Edit Stock").grid(row=r, column=0, sticky="w", pady=(10, 0)); r += 1
ttk.Entry(item_controls, textvariable=edit_stock_var).grid(row=r, column=0, sticky="ew", pady=2); r += 1
ttk.Button(item_controls, text="Update Stock", command=update_stock).grid(row=r, column=0, sticky="ew", pady=5)

update_list()

# Middle (Controls)
middle = tk.Frame(main_frame, bg="white", bd=1, relief="solid")
middle.grid(row=0, column=2, sticky="nsew", padx=10, pady=5)
middle.columnconfigure(0, weight=1)

row = 0
tk.Label(middle, text="Price (Rs)").grid(row=row, column=0, sticky="w", pady=(5, 0)); row += 1
tk.Entry(middle, textvariable=price_var, font=("Arial", 12), state="readonly").grid(row=row, column=0, sticky="ew", pady=5); row += 1
tk.Label(middle, text="Available Stock").grid(row=row, column=0, sticky="w", pady=(5, 0)); row += 1
tk.Entry(middle, textvariable=stock_var, font=("Arial", 12), state="readonly").grid(row=row, column=0, sticky="ew", pady=5); row += 1
tk.Label(middle, text="Quantity").grid(row=row, column=0, sticky="w", pady=(5, 0)); row += 1
tk.Entry(middle, textvariable=qty_var, font=("Arial", 12)).grid(row=row, column=0, sticky="ew", pady=5); row += 1

action_button(middle, "Add To Bill",   "#27ae60", add_to_bill).grid(row=row, column=0, sticky="ew", pady=10); row += 1
action_button(middle, "Save To Excel", "#2980b9", save_excel).grid(row=row, column=0, sticky="ew", pady=5); row += 1
action_button(middle, "Print Invoice", "#8e44ad", print_invoice).grid(row=row, column=0, sticky="ew", pady=5); row += 1
action_button(middle, "Clear Bill",    "#c0392b", clear_bill).grid(row=row, column=0, sticky="ew", pady=5); row += 1
tk.Button(middle, text="Cancel by Bill No", bg="orange", fg="white",
          command=cancel_bill_window).grid(row=row, column=0, sticky="ew", pady=5)

# Right (Bill Table)
right = tk.Frame(main_frame, bg="white", bd=1, relief="solid")
right.grid(row=0, column=3, sticky="nsew", padx=5)
right.rowconfigure(1, weight=1)
right.columnconfigure(0, weight=1)

info_frame = tk.Frame(right)
info_frame.grid(row=0, column=0, sticky="ew", pady=5)

tk.Label(info_frame, text="Customer Name:").grid(row=0, column=0, sticky="w", padx=5)
tk.Entry(info_frame, textvariable=customer_name_var).grid(row=0, column=1, sticky="ew")
tk.Label(info_frame, text="Phone:").grid(row=1, column=0, sticky="w", padx=5)
tk.Entry(info_frame, textvariable=customer_phone_var).grid(row=1, column=1, sticky="ew")
tk.Label(info_frame, text="Bill No:").grid(row=2, column=0, sticky="w", padx=5)
tk.Entry(info_frame, textvariable=bill_no_var, state="readonly").grid(row=2, column=1, sticky="ew")

table_frame = tk.Frame(right)
table_frame.grid(row=1, column=0, sticky="nsew")
table_frame.rowconfigure(0, weight=1)
table_frame.columnconfigure(0, weight=1)

cols = ("Item", "Price", "Qty", "Total")
style = ttk.Style()
style.theme_use("default")
style.configure("Treeview",
    background="white", foreground="black",
    rowheight=28, fieldbackground="white", font=("Segoe UI", 10))
style.configure("Treeview.Heading", font=("Segoe UI", 11, "bold"))

bill_table = ttk.Treeview(table_frame, columns=cols, show="headings")
for col in cols:
    bill_table.heading(col, text=col)
    bill_table.column(col, anchor="center")
bill_table.column("Item",  width=180, anchor="w")
bill_table.column("Price", width=80,  anchor="center")
bill_table.column("Qty",   width=60,  anchor="center")
bill_table.column("Total", width=100, anchor="center")
bill_table.tag_configure("odd",  background="#f2f2f2")
bill_table.tag_configure("even", background="#ffffff")

scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=bill_table.yview)
bill_table.configure(yscrollcommand=scrollbar.set)
bill_table.grid(row=0, column=0, sticky="nsew")
scrollbar.grid(row=0, column=1, sticky="ns")

total_frame = tk.Frame(right)
total_frame.grid(row=2, column=0, sticky="ew", pady=5)
tk.Label(total_frame, text="Grand Total (Rs):", font=("Arial", 12, "bold")).pack(side="left", padx=5)
tk.Label(total_frame, textvariable=total_var, font=("Arial", 12, "bold"), fg="green").pack(side="right", padx=10)

# BUG-19 FIX: status bar starts as "Ready"
status_bar = tk.Label(root, text="Ready", bd=1, relief="sunken", anchor="w", bg="#ecf0f1")
status_bar.pack(side="bottom", fill="x")

root.mainloop()
