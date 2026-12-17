import csv
import io
from typing import List
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


def generate_csv_report(audit_id: str, discrepancies: List[dict]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=[
            "discrepancy_id",
            "slot_id",
            "discrepancy_type",
            "expected_sku",
            "observed_sku",
            "expected_qty",
            "observed_qty",
            "confidence",
            "resolved",
        ],
    )
    writer.writeheader()
    for d in discrepancies:
        writer.writerow({k: d.get(k, "") for k in writer.fieldnames})
    return buf.getvalue()


def generate_pdf_report(audit_run: dict, discrepancies: List[dict]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    width, height = letter

    c.setFont("Helvetica-Bold", 16)
    c.drawString(48, height - 54, "Veritas Warehouse Inventory Audit Report")

    c.setFont("Helvetica", 10)
    c.drawString(48, height - 76, f"Audit ID: {audit_run['audit_id']}")
    c.drawString(48, height - 92, f"Status: {audit_run['status']} | Slots Scanned: {audit_run['total_slots_scanned']} | Discrepancies: {audit_run['discrepancy_count']}")

    y = height - 128
    c.setFont("Helvetica-Bold", 10)
    c.drawString(48, y, "Slot ID")
    c.drawString(145, y, "Type")
    c.drawString(275, y, "Expected")
    c.drawString(385, y, "Observed")
    c.drawString(495, y, "Conf.")
    y -= 16

    c.setFont("Helvetica", 9)
    if not discrepancies:
        c.drawString(48, y, "No discrepancies detected during this audit run.")
    for d in discrepancies:
        if y < 60:
            c.showPage()
            y = height - 54
            c.setFont("Helvetica", 9)
        c.drawString(48, y, str(d["slot_id"]))
        c.drawString(145, y, str(d["discrepancy_type"]))
        c.drawString(275, y, f"{d['expected_sku']} x{d['expected_qty']}")
        c.drawString(385, y, f"{d['observed_sku']} x{d['observed_qty']}")
        c.drawString(495, y, f"{d['confidence']:.2f}")
        y -= 16

    c.save()
    return buf.getvalue()

