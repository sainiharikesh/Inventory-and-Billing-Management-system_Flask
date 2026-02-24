"""
invoice.py – PDF invoice generator (Flask version)
"""

import os
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import pagesizes
from reportlab.lib.units import inch
from datetime import datetime


def generate_invoice(bill_no, customer_name, mobile, items, total_amount, output_dir=None):
    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(__file__), "invoices")
    os.makedirs(output_dir, exist_ok=True)
    filename = os.path.join(output_dir, f"Invoice_{bill_no}.pdf")

    doc      = SimpleDocTemplate(filename, pagesize=pagesizes.A4)
    elements = []
    styles   = getSampleStyleSheet()

    elements.append(Paragraph("<b>GR Notebook House</b>", styles["Title"]))
    elements.append(Paragraph("Address: GangaJi Ki Kothi, Kauroli Road, Gangapur City", styles["Normal"]))
    elements.append(Paragraph("Phone: 9079764569", styles["Normal"]))
    elements.append(Spacer(1, 0.3 * inch))
    elements.append(Paragraph(f"Invoice No: {bill_no}", styles["Normal"]))
    elements.append(Paragraph(f"Date: {datetime.now().strftime('%d-%m-%Y')}", styles["Normal"]))
    elements.append(Spacer(1, 0.2 * inch))
    elements.append(Paragraph(f"Customer Name: {customer_name}", styles["Normal"]))
    elements.append(Paragraph(f"Mobile: {mobile}", styles["Normal"]))
    elements.append(Spacer(1, 0.3 * inch))

    data = [["Item", "Price (Rs.)", "Qty", "Total (Rs.)"]]
    for item in items:
        data.append([item[0], f"{item[1]:,}", item[2], f"{item[3]:,}"])
    data.append(["", "", "Grand Total", f"Rs.{total_amount:,}"])

    table = Table(data, colWidths=[210, 80, 60, 90])
    table.setStyle(TableStyle([
        ("BACKGROUND",  (0, 0),  (-1, 0),  colors.HexColor("#2c3e50")),
        ("TEXTCOLOR",   (0, 0),  (-1, 0),  colors.white),
        ("FONTNAME",    (0, 0),  (-1, 0),  "Helvetica-Bold"),
        ("FONTNAME",    (0, 1),  (-1, -1), "Helvetica"),
        ("FONTSIZE",    (0, 0),  (-1, -1), 10),
        ("ALIGN",       (1, 1),  (-1, -1), "CENTER"),
        ("GRID",        (0, 0),  (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#f2f2f2")]),
        ("FONTNAME",    (0, -1), (-1, -1), "Helvetica-Bold"),
        ("BACKGROUND",  (0, -1), (-1, -1), colors.HexColor("#ecf0f1")),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 0.5 * inch))
    elements.append(Paragraph("Thank You! Visit Again", styles["Normal"]))

    doc.build(elements)
    return filename
