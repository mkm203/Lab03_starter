"""Orders area: place, read, pay and cancel orders.

Coupling you will remove in Lab 3 (each line is marked COUPLING below):
reads the catalogue's products, writes the fulfilment area's schedules, and calls the
payments area in-process.
"""
from __future__ import annotations

import re

from flask import Blueprint, request

from . import payments
from .db import ApiError, get_db, new_id, now_iso

bp = Blueprint("orders", __name__, url_prefix="/orders")
PHONE = re.compile(r"^6[0-9]{8}$")
DELIVERY_FEE_FCFA = 500
CANCELLABLE = ("created", "paid", "progress")


def validate_order(payload) -> tuple[list[dict], dict]:
    """Check a POST /orders body; return (items, delivery) or raise ApiError(422)."""
    if not isinstance(payload, dict):
        raise ApiError(422, "the body must be a JSON object")
    items, delivery = payload.get("items"), payload.get("delivery")
    if not isinstance(items, list) or not 1 <= len(items) <= 50:
        raise ApiError(422, "items: a list of 1 to 50 items is required")
    for n, item in enumerate(items):
        if not isinstance(item, dict) or not isinstance(item.get("product_id"), str):
            raise ApiError(422, f"items[{n}].product_id: a string is required")
        quantity = item.get("quantity")
        if not isinstance(quantity, int) or isinstance(quantity, bool) or not 1 <= quantity <= 100:
            raise ApiError(422, f"items[{n}].quantity: an integer from 1 to 100 is required")
        note = item.get("note")
        if note is not None and (not isinstance(note, str) or len(note) > 140):
            raise ApiError(422, f"items[{n}].note: a string of at most 140 characters")
    if not isinstance(delivery, dict):
        raise ApiError(422, "delivery: an object is required")
    quarter, landmark, phone = delivery.get("quarter"), delivery.get("landmark"), delivery.get("phone")
    if not isinstance(quarter, str) or not 1 <= len(quarter) <= 60:
        raise ApiError(422, "delivery.quarter: a string of 1 to 60 characters is required")
    if landmark is not None and (not isinstance(landmark, str) or len(landmark) > 140):
        raise ApiError(422, "delivery.landmark: a string of at most 140 characters")
    if not isinstance(phone, str) or not PHONE.match(phone):
        raise ApiError(422, "delivery.phone: nine digits starting with 6 are required")
    return items, delivery


def order_json(conn, row) -> dict:
    """The v1.0 representation; optional fields that were not set are omitted, never null."""
    items = []
    for i in conn.execute("SELECT product_id, quantity, note FROM order_items WHERE order_id = ? "
                          "ORDER BY position", (row["id"],)):
        item = {"product_id": i["product_id"], "quantity": i["quantity"]}
        if i["note"] is not None:
            item["note"] = i["note"]
        items.append(item)
    delivery = {"quarter": row["quarter"], "phone": row["phone"]}
    if row["landmark"] is not None:
        delivery["landmark"] = row["landmark"]
    return {"id": row["id"], "created": row["created"], "status": row["status"],
            "items": items, "delivery": delivery}


def load_order(conn, order_id: str):
    row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if row is None:
        raise ApiError(404, f"order {order_id} not found")
    return row


def int_arg(name: str, default: int, low: int, high: int | None) -> int:
    raw = request.args.get(name, str(default))
    if not raw.isdigit() or int(raw) < low or (high is not None and int(raw) > high):
        bound = f"between {low} and {high}" if high is not None else f"of at least {low}"
        raise ApiError(422, f"{name} must be an integer {bound}")
    return int(raw)


@bp.get("")
def list_orders():
    limit, offset = int_arg("limit", 10, 1, 100), int_arg("offset", 0, 0, None)
    conn = get_db()
    rows = conn.execute("SELECT * FROM orders ORDER BY created DESC, id LIMIT ? OFFSET ?",
                        (limit, offset)).fetchall()
    return {"orders": [order_json(conn, r) for r in rows]}


@bp.post("")
def create_order():
    items, delivery = validate_order(request.get_json(silent=True))
    conn = get_db()
    for n, item in enumerate(items):
        product = conn.execute("SELECT name, available FROM products WHERE id = ?",     # COUPLING
                               (item["product_id"],)).fetchone()
        if product is None:
            raise ApiError(422, f"items[{n}]: unknown product {item['product_id']}")
        if not product["available"]:
            raise ApiError(422, f"items[{n}]: {product['name']} is not available")
    order_id = new_id("order")
    with conn:
        conn.execute("INSERT INTO orders VALUES (?, NULL, ?, 'created', ?, ?, ?)",
                     (order_id, now_iso(), delivery["quarter"], delivery.get("landmark"), delivery["phone"]))
        conn.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?)",
                         [(order_id, n, i["product_id"], i["quantity"], i.get("note")) for n, i in enumerate(items)])
    return order_json(conn, load_order(conn, order_id)), 201


@bp.get("/<order_id>")
def get_order(order_id: str):
    conn = get_db()
    return order_json(conn, load_order(conn, order_id))


@bp.post("/<order_id>/pay")
def pay_order(order_id: str):
    conn = get_db()
    order = load_order(conn, order_id)
    if order["status"] != "created":
        raise ApiError(409, f"order {order_id} is {order['status']}: "
                            "only a created order can be paid")
    vendors = [r["vendor_id"] for r in conn.execute(                             # COUPLING
        "SELECT p.vendor_id FROM order_items i JOIN products p ON p.id = i.product_id "
        "WHERE i.order_id = ? GROUP BY p.vendor_id ORDER BY MIN(i.position)", (order_id,))]
    charge = payments.charge(conn, order_id)                                     # COUPLING
    if charge["status"] != "confirmed":
        conn.commit()                                # keep the record of the declined attempt
        raise ApiError(402, f"payment declined by NkapPay ({charge['provider_ref']})")
    now = now_iso()
    with conn:                                       # one transaction: payment, schedules, status
        for vendor_id in vendors:
            conn.execute("INSERT INTO schedules VALUES (?, ?, ?, 'pending', ?, ?)",  # COUPLING
                         (new_id("schedule"), order_id, vendor_id, now, now))
        conn.execute("UPDATE orders SET status = 'progress' WHERE id = ?", (order_id,))
    return order_json(conn, load_order(conn, order_id))


@bp.post("/<order_id>/cancel")
def cancel_order(order_id: str):
    conn = get_db()
    order = load_order(conn, order_id)
    if order["status"] not in CANCELLABLE:
        raise ApiError(409, f"order {order_id} is {order['status']}: only a created, paid or "
                            "in-progress order can be cancelled")
    with conn:
        conn.execute("UPDATE schedules SET status = 'cancelled' WHERE order_id = ? "     # COUPLING
                     "AND status IN ('pending', 'preparing')", (order_id,))
        conn.execute("UPDATE orders SET status = 'cancelled' WHERE id = ?", (order_id,))
    return order_json(conn, load_order(conn, order_id))
