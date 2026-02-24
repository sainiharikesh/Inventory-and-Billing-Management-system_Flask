"""
app.py – Flask web application for GR Notebook House Billing & Inventory System
"""

import os
import uuid
import json
from datetime import datetime, date
from flask import (Flask, render_template, request, jsonify,
                   redirect, url_for, send_file, session, flash)

from database import (
    init_db, load_products, save_product, delete_product,
    load_raw_materials, save_raw_material, get_low_stock_materials,
    add_purchase, get_purchase_history, get_consumption_report,
    save_bill, cancel_bill_by_number, search_bills_by_date,
    get_monthly_summary, get_daily_summary,
    add_expense, get_expenses_by_date, get_expenses_by_date_range,
    save_production_history, get_production_history,
    load_default_materials_from_json, load_default_products_from_json,
    backup_db, get_connection,
)
from production import consume_raw_material
from invoice import generate_invoice

app = Flask(__name__)
app.secret_key = os.urandom(24)

# ── Bootstrap ─────────────────────────────────────────────────────────────────
init_db()
load_default_materials_from_json()
load_default_products_from_json()


def _new_bill_number():
    return str(uuid.uuid4())[:8].upper()


# ── INDEX / BILLING ──────────────────────────────────────────────────────────

@app.route("/")
def index():
    products = load_products()
    today = date.today().strftime("%Y-%m-%d")
    sales, purchases, expenses, profit = get_daily_summary(today)
    low_stock = get_low_stock_materials()
    if "bill_no" not in session:
        session["bill_no"] = _new_bill_number()
    if "bill_items" not in session:
        session["bill_items"] = []
    return render_template(
        "index.html",
        products=products,
        bill_items=session["bill_items"],
        bill_no=session["bill_no"],
        grand_total=sum(i[3] for i in session["bill_items"]),
        today_sales=sales,
        today_profit=profit,
        low_stock_count=len(low_stock),
    )


@app.route("/api/product/<name>")
def get_product(name):
    for p in load_products():
        if p["name"] == name:
            return jsonify(p)
    return jsonify({"error": "Not found"}), 404


@app.route("/api/bill/add", methods=["POST"])
def bill_add():
    data         = request.json
    product_name = data.get("name")
    qty          = int(data.get("qty", 0))

    if qty <= 0:
        return jsonify({"error": "Invalid quantity"}), 400

    products = load_products()
    product  = next((p for p in products if p["name"] == product_name), None)
    if not product:
        return jsonify({"error": "Product not found"}), 404
    if qty > product["stock"]:
        return jsonify({"error": f"Only {product['stock']} in stock"}), 400

    product["stock"] -= qty
    save_product(product)

    if "bill_items" not in session:
        session["bill_items"] = []
    items = session["bill_items"]
    items.append([product_name, product["price"], qty, product["price"] * qty])
    session["bill_items"] = items
    session.modified = True

    return jsonify({
        "items": session["bill_items"],
        "grand_total": sum(i[3] for i in session["bill_items"]),
        "new_stock": product["stock"],
    })


@app.route("/api/bill/clear", methods=["POST"])
def bill_clear():
    items = session.get("bill_items", [])
    conn  = get_connection()
    for name, price, qty, total in items:
        conn.execute("UPDATE products SET stock = stock + ? WHERE name = ?", (qty, name))
    conn.commit()
    conn.close()
    session["bill_items"] = []
    session["bill_no"]    = _new_bill_number()
    session.modified = True
    return jsonify({"ok": True, "bill_no": session["bill_no"]})


@app.route("/api/bill/remove_item", methods=["POST"])
def bill_remove_item():
    idx = request.json.get("index")
    items = session.get("bill_items", [])
    if 0 <= idx < len(items):
        item = items.pop(idx)
        name, price, qty, total = item
        conn = get_connection()
        conn.execute("UPDATE products SET stock = stock + ? WHERE name = ?", (qty, name))
        conn.commit()
        conn.close()
        session["bill_items"] = items
        session.modified = True
    return jsonify({
        "items": session.get("bill_items", []),
        "grand_total": sum(i[3] for i in session.get("bill_items", [])),
    })


@app.route("/api/bill/save", methods=["POST"])
def bill_save():
    data          = request.json
    customer_name = data.get("customer_name", "").strip()
    phone         = data.get("phone", "").strip()
    items         = session.get("bill_items", [])
    bill_no       = session.get("bill_no", _new_bill_number())

    if not customer_name or not phone:
        return jsonify({"error": "Customer name and phone required"}), 400
    if not items:
        return jsonify({"error": "Bill is empty"}), 400

    grand_total = sum(i[3] for i in items)
    save_bill(bill_no, customer_name, phone, items, grand_total)

    # Generate invoice PDF
    inv_path = generate_invoice(bill_no, customer_name, phone, items, grand_total,
                                 output_dir=os.path.join(app.root_path, "invoices"))

    session["bill_items"] = []
    session["bill_no"]    = _new_bill_number()
    session.modified = True

    return jsonify({"ok": True, "bill_no": bill_no, "invoice_url": f"/invoice/{bill_no}"})


@app.route("/invoice/<bill_no>")
def download_invoice(bill_no):
    path = os.path.join(app.root_path, "invoices", f"Invoice_{bill_no}.pdf")
    if not os.path.exists(path):
        return "Invoice not found", 404
    return send_file(path, as_attachment=True, download_name=f"Invoice_{bill_no}.pdf")


@app.route("/api/bill/cancel", methods=["POST"])
def bill_cancel():
    bill_number = request.json.get("bill_number", "").strip()
    if not bill_number:
        return jsonify({"error": "Bill number required"}), 400
    success = cancel_bill_by_number(bill_number)
    if success:
        return jsonify({"ok": True})
    return jsonify({"error": "Bill not found or already cancelled"}), 404


# ── PRODUCTS ─────────────────────────────────────────────────────────────────

@app.route("/products")
def products_page():
    products = load_products()
    return render_template("products.html", products=products)


@app.route("/api/products/add", methods=["POST"])
def product_add():
    data = request.json
    name  = data.get("name", "").strip()
    price = float(data.get("price", 0))
    stock = int(data.get("stock", 0))
    if not name or price <= 0:
        return jsonify({"error": "Invalid data"}), 400
    save_product({"name": name, "price": price, "stock": stock})
    return jsonify({"ok": True})


@app.route("/api/products/delete", methods=["POST"])
def product_delete():
    name = request.json.get("name", "").strip()
    if not name:
        return jsonify({"error": "Name required"}), 400
    delete_product(name)
    return jsonify({"ok": True})


@app.route("/api/products/update_stock", methods=["POST"])
def product_update_stock():
    data  = request.json
    name  = data.get("name", "").strip()
    stock = int(data.get("stock", 0))
    prods = load_products()
    for p in prods:
        if p["name"] == name:
            p["stock"] = stock
            save_product(p)
            return jsonify({"ok": True})
    return jsonify({"error": "Not found"}), 404


# ── RAW MATERIALS ─────────────────────────────────────────────────────────────

@app.route("/materials")
def materials_page():
    materials = load_raw_materials()
    low_stock = get_low_stock_materials()
    return render_template("materials.html", materials=materials, low_stock=low_stock)


@app.route("/api/materials/add", methods=["POST"])
def material_add():
    data = request.json
    save_raw_material({
        "name":      data.get("name", "").strip(),
        "unit":      data.get("unit", "").strip(),
        "stock":     float(data.get("stock", 0)),
        "min_stock": float(data.get("min_stock", 5)),
    })
    return jsonify({"ok": True})


@app.route("/api/materials/purchase", methods=["POST"])
def material_purchase():
    data        = request.json
    material_id = int(data.get("material_id"))
    qty         = float(data.get("quantity"))
    cost        = float(data.get("cost_per_unit"))
    vendor      = data.get("vendor", "").strip()
    if qty <= 0 or cost <= 0:
        return jsonify({"error": "Qty and cost must be > 0"}), 400
    add_purchase(material_id, qty, cost, vendor)
    return jsonify({"ok": True})


@app.route("/api/materials/purchases")
def material_purchases():
    rows = get_purchase_history()
    return jsonify([list(r) for r in rows])


@app.route("/api/materials/consumption")
def material_consumption():
    rows = get_consumption_report()
    return jsonify([list(r) for r in rows])


@app.route("/api/materials/low_stock")
def low_stock():
    return jsonify([list(r) for r in get_low_stock_materials()])


# ── PRODUCTION ────────────────────────────────────────────────────────────────

@app.route("/production")
def production_page():
    products  = load_products()
    today     = date.today().strftime("%Y-%m-%d")
    history   = get_production_history(today, today)
    return render_template("production.html", products=products, history=history)


@app.route("/api/production/produce", methods=["POST"])
def produce():
    data         = request.json
    product_name = data.get("product_name", "").strip()
    qty          = int(data.get("quantity", 0))
    if not product_name or qty <= 0:
        return jsonify({"error": "Invalid input"}), 400

    success, material_cost, err = consume_raw_material(product_name, qty)
    if not success:
        return jsonify({"error": err}), 400

    prods = load_products()
    for p in prods:
        if p["name"] == product_name:
            p["stock"] += qty
            save_product(p)
            save_production_history(product_name, qty, cost=material_cost)
            return jsonify({"ok": True, "material_cost": material_cost, "new_stock": p["stock"]})

    return jsonify({"error": "Product not found"}), 404


@app.route("/api/production/history")
def production_history():
    start = request.args.get("start", date.today().strftime("%Y-%m-%d"))
    end   = request.args.get("end",   date.today().strftime("%Y-%m-%d"))
    rows  = get_production_history(start, end)
    return jsonify([list(r) for r in rows])


# ── BILLS SEARCH ──────────────────────────────────────────────────────────────

@app.route("/bills")
def bills_page():
    today   = date.today().strftime("%Y-%m-%d")
    results = search_bills_by_date(today)
    return render_template("bills.html", results=results, search_date=today)


@app.route("/api/bills/search")
def bills_search():
    search_date = request.args.get("date", "")
    results = search_bills_by_date(search_date)
    return jsonify([list(r) for r in results])


@app.route("/api/bills/monthly")
def bills_monthly():
    month         = request.args.get("month", datetime.now().strftime("%Y-%m"))
    count, total  = get_monthly_summary(month)
    return jsonify({"count": count, "total": total or 0})


# ── EXPENSES ──────────────────────────────────────────────────────────────────

@app.route("/expenses")
def expenses_page():
    today = date.today().strftime("%Y-%m-%d")
    rows  = get_expenses_by_date(today)
    total = sum(r[2] for r in rows)
    return render_template("expenses.html", rows=rows, total=total, today=today)


@app.route("/api/expenses/add", methods=["POST"])
def expense_add():
    data   = request.json
    name   = data.get("name", "").strip()
    amount = float(data.get("amount", 0))
    exp_date = data.get("date", date.today().strftime("%Y-%m-%d"))
    if not name or amount <= 0:
        return jsonify({"error": "Invalid data"}), 400
    add_expense(name, amount, exp_date)
    return jsonify({"ok": True})


@app.route("/api/expenses/by_date")
def expenses_by_date():
    d    = request.args.get("date", date.today().strftime("%Y-%m-%d"))
    rows = get_expenses_by_date(d)
    return jsonify([list(r) for r in rows])


@app.route("/api/expenses/range")
def expenses_range():
    start = request.args.get("start", date.today().strftime("%Y-%m-%d"))
    end   = request.args.get("end",   date.today().strftime("%Y-%m-%d"))
    rows  = get_expenses_by_date_range(start, end)
    return jsonify([list(r) for r in rows])


# ── DASHBOARD / SUMMARY ───────────────────────────────────────────────────────

@app.route("/api/summary/today")
def summary_today():
    today = date.today().strftime("%Y-%m-%d")
    sales, purchases, expenses, profit = get_daily_summary(today)
    return jsonify({
        "date":      today,
        "sales":     sales,
        "purchases": purchases,
        "expenses":  expenses,
        "profit":    profit,
    })


# ── BACKUP ────────────────────────────────────────────────────────────────────

@app.route("/api/backup", methods=["POST"])
def do_backup():
    try:
        dst = backup_db()
        return jsonify({"ok": True, "file": os.path.basename(dst)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)
