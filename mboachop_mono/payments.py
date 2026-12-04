"""Payments area: charges taken through NkapPay (the provider's rule is simulated in-process).

NkapPay (fictional) confirms every charge except when the phone number ends in 99.
Coupling: charge() reads the orders area's tables and the catalogue's prices to work out
the amount, and the orders area calls charge() directly; the two modules import each other.
"""
from __future__ import annotations

from flask import Blueprint, request

from . import orders
from .db import get_db, new_id, now_iso

bp = Blueprint("payments", __name__, url_prefix="/payments")


def payment_json(row) -> dict:
    return {key: row[key] for key in ("id", "order_id", "phone", "amount_fcfa", "status",
                                      "provider_ref", "created")}


def charge(conn, order_id: str) -> dict:
    """Charge the customer of an order and record the attempt; the caller commits."""
    row = conn.execute(                                                          # COUPLING
        "SELECT o.phone, SUM(i.quantity * p.price_fcfa) AS subtotal FROM orders o "
        "JOIN order_items i ON i.order_id = o.id JOIN products p ON p.id = i.product_id "
        "WHERE o.id = ?", (order_id,)).fetchone()
    taken = conn.execute("SELECT COUNT(*) FROM payments").fetchone()[0]
    payment = {"id": new_id("payment"), "order_id": order_id, "phone": row["phone"],
               "amount_fcfa": row["subtotal"] + orders.DELIVERY_FEE_FCFA,         # COUPLING
               "status": "declined" if row["phone"].endswith("99") else "confirmed",
               "provider_ref": f"NKP-{taken + 1:06d}", "created": now_iso()}
    conn.execute("INSERT INTO payments VALUES (:id, :order_id, :phone, :amount_fcfa, :status, "
                 ":provider_ref, :created)", payment)
    return payment


@bp.get("")
def list_payments():
    order_id = request.args.get("order_id")
    sql, args = "SELECT * FROM payments", []
    if order_id is not None:
        sql, args = sql + " WHERE order_id = ?", [order_id]
    rows = get_db().execute(sql + " ORDER BY created, id", args).fetchall()
    return {"payments": [payment_json(r) for r in rows]}
