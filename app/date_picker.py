"""
date_picker.py
A self-contained calendar popup for tkinter (no third-party packages needed).

Usage
-----
from date_picker import DatePickerEntry

# Drop-in replacement for tk.Entry – holds a YYYY-MM-DD string
widget = DatePickerEntry(parent)
widget.pack()
date_str = widget.get()          # "2025-07-14"
widget.set("2025-01-01")         # pre-fill a date
"""

import tkinter as tk
from tkinter import ttk
import calendar
from datetime import date, datetime


class _CalendarPopup(tk.Toplevel):
    """Internal popup that lets the user click a date on a month grid."""

    def __init__(self, parent, initial: date, callback):
        super().__init__(parent)
        self.overrideredirect(True)          # borderless popup
        self.resizable(False, False)
        self.grab_set()
        self.lift()

        self._callback = callback
        self._year  = initial.year
        self._month = initial.month
        self._today = date.today()

        # ── colours ──────────────────────────────────────────────────────
        self._HEADER_BG  = "#2c3e50"
        self._HEADER_FG  = "#ffffff"
        self._TODAY_BG   = "#3498db"
        self._TODAY_FG   = "#ffffff"
        self._SEL_BG     = "#27ae60"
        self._SEL_FG     = "#ffffff"
        self._WE_FG      = "#c0392b"      # weekend colour
        self._HOVER_BG   = "#dff0d8"

        self._build_ui()
        self._render()
        self._position(parent)

        # Close when clicking outside
        self.bind("<FocusOut>", lambda _: self.destroy())

    # ── layout ────────────────────────────────────────────────────────────

    def _build_ui(self):
        self.configure(bd=1, relief="solid", bg="#ffffff")

        # Header row: ◄  Month Year  ►
        hdr = tk.Frame(self, bg=self._HEADER_BG)
        hdr.pack(fill="x")

        btn_kw = dict(bg=self._HEADER_BG, fg=self._HEADER_FG,
                      relief="flat", font=("Segoe UI", 11, "bold"),
                      activebackground="#34495e", activeforeground="white",
                      cursor="hand2", bd=0)

        tk.Button(hdr, text="◄", command=self._prev_month, **btn_kw).pack(side="left",  padx=6, pady=4)
        tk.Button(hdr, text="►", command=self._next_month, **btn_kw).pack(side="right", padx=6, pady=4)

        self._title_var = tk.StringVar()
        tk.Label(hdr, textvariable=self._title_var,
                 bg=self._HEADER_BG, fg=self._HEADER_FG,
                 font=("Segoe UI", 11, "bold")).pack(expand=True)

        # Day-of-week header
        dow_frame = tk.Frame(self, bg="#ecf0f1")
        dow_frame.pack(fill="x")
        days = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
        for i, d in enumerate(days):
            fg = self._WE_FG if i >= 5 else "#2c3e50"
            tk.Label(dow_frame, text=d, width=3, fg=fg,
                     bg="#ecf0f1", font=("Segoe UI", 8, "bold")).grid(row=0, column=i, padx=2, pady=2)

        # Day grid container
        self._grid_frame = tk.Frame(self, bg="#ffffff")
        self._grid_frame.pack(padx=4, pady=(0, 4))

        # Today button
        tk.Button(self, text="Today", relief="flat", cursor="hand2",
                  bg="#ecf0f1", font=("Segoe UI", 8),
                  command=self._go_today).pack(fill="x", padx=4, pady=(0, 4))

    def _render(self):
        """Rebuild the day buttons for the current month/year."""
        for w in self._grid_frame.winfo_children():
            w.destroy()

        self._title_var.set(f"{calendar.month_name[self._month]}  {self._year}")

        cal = calendar.monthcalendar(self._year, self._month)

        for r, week in enumerate(cal):
            for c, day in enumerate(week):
                if day == 0:
                    tk.Label(self._grid_frame, text="", width=3,
                             bg="#ffffff").grid(row=r, column=c, padx=2, pady=2)
                    continue

                d = date(self._year, self._month, day)
                is_today = (d == self._today)
                is_we    = (c >= 5)

                bg = self._TODAY_BG if is_today else "#ffffff"
                fg = (self._TODAY_FG if is_today
                      else self._WE_FG if is_we
                      else "#2c3e50")

                btn = tk.Button(
                    self._grid_frame,
                    text=str(day),
                    width=3,
                    relief="flat",
                    bg=bg, fg=fg,
                    font=("Segoe UI", 9, "bold" if is_today else "normal"),
                    cursor="hand2",
                    command=lambda _d=d: self._select(_d),
                )
                btn.grid(row=r, column=c, padx=2, pady=2)

                # Hover effect
                btn.bind("<Enter>", lambda e, b=btn, ob=bg: b.configure(bg=self._HOVER_BG))
                btn.bind("<Leave>", lambda e, b=btn, ob=bg: b.configure(bg=ob))

    def _select(self, d: date):
        self._callback(d)
        self.destroy()

    def _prev_month(self):
        if self._month == 1:
            self._month, self._year = 12, self._year - 1
        else:
            self._month -= 1
        self._render()

    def _next_month(self):
        if self._month == 12:
            self._month, self._year = 1, self._year + 1
        else:
            self._month += 1
        self._render()

    def _go_today(self):
        self._select(self._today)

    def _position(self, parent):
        self.update_idletasks()
        try:
            x = parent.winfo_rootx()
            y = parent.winfo_rooty() + parent.winfo_height()
        except Exception:
            x, y = 100, 100
        sw = self.winfo_screenwidth()
        w  = self.winfo_width()
        if x + w > sw:
            x = sw - w - 5
        self.geometry(f"+{x}+{y}")


# ── Public widget ──────────────────────────────────────────────────────────────

class DatePickerEntry(tk.Frame):
    """
    A compound widget: a read-only Entry showing a date + a 📅 button.

    API mirrors tk.Entry for the parts callers use:
      .get()        → "YYYY-MM-DD"
      .set(str)     → set date from "YYYY-MM-DD" string
      .configure()  → forwarded to inner Entry
    """

    def __init__(self, parent, initial_date: date = None, width: int = 12, **kw):
        super().__init__(parent, bg=parent.cget("bg") if hasattr(parent, "cget") else "#ffffff")

        if initial_date is None:
            initial_date = date.today()

        self._date_var = tk.StringVar(value=initial_date.strftime("%Y-%m-%d"))

        self._entry = tk.Entry(
            self, textvariable=self._date_var,
            width=width, state="readonly",
            readonlybackground="#ffffff",
            font=("Segoe UI", 10),
            relief="solid", bd=1,
            cursor="hand2",
            **{k: v for k, v in kw.items() if k not in ("width",)}
        )
        self._entry.pack(side="left")

        self._btn = tk.Button(
            self, text="📅",
            relief="flat", bd=0,
            bg="#3498db", fg="white",
            activebackground="#2980b9",
            font=("Segoe UI", 10),
            cursor="hand2",
            command=self._open_popup,
        )
        self._btn.pack(side="left", padx=(2, 0))

        self._entry.bind("<Button-1>", lambda _: self._open_popup())

    def _open_popup(self):
        try:
            current = datetime.strptime(self._date_var.get(), "%Y-%m-%d").date()
        except ValueError:
            current = date.today()

        _CalendarPopup(self._entry, current, self._on_date_selected)

    def _on_date_selected(self, d: date):
        self._date_var.set(d.strftime("%Y-%m-%d"))

    def get(self) -> str:
        return self._date_var.get()

    def set(self, value: str):
        """Accept a YYYY-MM-DD string."""
        self._date_var.set(value)

    def configure(self, **kw):
        self._entry.configure(**kw)

    # Allow the widget to be used where a StringVar is expected
    @property
    def var(self):
        return self._date_var
