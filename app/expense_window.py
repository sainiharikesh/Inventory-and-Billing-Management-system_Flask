import tkinter as tk
from tkinter import messagebox
from datetime import datetime, date
from database import add_expense, get_expenses_by_date, get_expenses_by_date_range
from date_picker import DatePickerEntry


def open_expense_window():

    window = tk.Toplevel()
    window.title("Factory Expenses")
    window.geometry("500x580")

    today_str = date.today().strftime("%Y-%m-%d")

    tk.Label(window, text="FACTORY EXPENSE MANAGER",
             font=("Arial", 14, "bold")).pack(pady=10)

    tk.Label(window, text=f"Today: {today_str}",
             font=("Arial", 10)).pack(pady=5)

    # ------------------ Add Expense Section ------------------

    tk.Label(window, text="Expense Name").pack()
    name_entry = tk.Entry(window, width=30)
    name_entry.pack()

    tk.Label(window, text="Amount").pack()
    amount_entry = tk.Entry(window, width=30)
    amount_entry.pack()

    # ------------------ Listbox ------------------

    tk.Label(window, text="Expense Records").pack(pady=5)

    listbox = tk.Listbox(window, width=60, height=12)
    listbox.pack()

    total_label = tk.Label(window, text="Total: ₹0",
                           font=("Arial", 12, "bold"))
    total_label.pack(pady=5)

    # ------------------ Functions ------------------

    def refresh_today():
        listbox.delete(0, tk.END)
        rows = get_expenses_by_date(today_str)

        total = 0
        for expense_id, name, amount, exp_date in rows:
            listbox.insert(tk.END, f"{exp_date} | {name} | ₹{amount}")
            total += float(amount)

        total_label.config(text=f"Total: ₹{total}")

    def save_expense():
        name = name_entry.get().strip()
        amount = amount_entry.get().strip()

        if not name or not amount:
            messagebox.showerror("Error", "Fill all fields")
            return

        try:
            amount = float(amount)
        except ValueError:
            messagebox.showerror("Error", "Invalid amount")
            return

        add_expense(name, amount, today_str)

        name_entry.delete(0, tk.END)
        amount_entry.delete(0, tk.END)

        refresh_today()

    # ------------------ Date Range Search ------------------

    tk.Label(window, text="Search By Date Range",
             font=("Arial", 12, "bold")).pack(pady=10)

    range_frame = tk.Frame(window)
    range_frame.pack(pady=4)

    tk.Label(range_frame, text="From:").grid(row=0, column=0, padx=6, pady=4, sticky="e")
    from_picker = DatePickerEntry(range_frame)
    from_picker.grid(row=0, column=1, padx=4)

    tk.Label(range_frame, text="To:").grid(row=0, column=2, padx=6, pady=4, sticky="e")
    to_picker = DatePickerEntry(range_frame)
    to_picker.grid(row=0, column=3, padx=4)

    def search_range():
        start_date = from_picker.get()
        end_date   = to_picker.get()

        rows = get_expenses_by_date_range(start_date, end_date)

        listbox.delete(0, tk.END)

        total = 0
        for expense_id, name, amount, exp_date in rows:
            listbox.insert(tk.END, f"{exp_date} | {name} | ₹{amount}")
            total += float(amount)

        total_label.config(text=f"Total: ₹{total}")

    # ------------------ Buttons ------------------

    tk.Button(window, text="Add Expense",
              command=save_expense,
              bg="green", fg="white").pack(pady=5)

    tk.Button(window, text="Show Today",
              command=refresh_today).pack(pady=3)

    tk.Button(window, text="Search Range",
              command=search_range).pack(pady=3)

    refresh_today()
