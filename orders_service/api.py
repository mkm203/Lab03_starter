"""The Orders service's HTTP interface: the monolith's orders area, minus its reach into others.

Products are checked through the Catalogue adapter, charges go through the Payments adapter,
schedules are created and cancelled through the Fulfilment adapter. The adapters are
injected by create_app and reached with ports().
"""
from __future__ import annotations

import re

from flask import Blueprint, current_app, request

from .adapters import DependencyError
from .db import get_db, new_id, now_iso

bp = Blueprint("orders", __name__, url_prefix="/orders")
PHONE = re.compile(r"^6[0-9]{8}$")
DELIVERY_FEE_FCFA = 500
CANCELLABLE = ("created", "paid", "progress")


class ApiError(Exception):
    """An error answered as {"detail": message} with the given HTTP status."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def ports():
    """(catalogue, fulfilment, payments): the adapters given to create_app."""
    adapters = current_app.extensions["orders_ports"]
    return adapters["catalogue"], adapters["fulfilment"], adapters["payments"]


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
    """GET /orders?limit=1..100&offset=0.. -> {"orders": [...]}, newest first (as the monolith)."""
    raise NotImplementedError("TODO M2: list_orders -- int_arg limit/offset, newest first, order_json")


@bp.post("")
def create_order():
    """POST /orders -> 201 the order; 422 when invalid or a product is unknown or unavailable (the
    Catalogue is asked through its adapter, never read from a table); 503 when the Catalogue fails."""
    raise NotImplementedError("TODO M2: create_order -- validate_order, ask the Catalogue adapter about each product (422), INSERT, 201")


@bp.get("/<order_id>")
def get_order(order_id: str):
    """GET /orders/{order_id} -> the order; 404 {"detail": "order <id> not found"}."""
    raise NotImplementedError("TODO M2: get_order -- load_order then order_json")


@bp.post("/<order_id>/pay")
def pay_order(order_id: str):
    """POST /orders/{order_id}/pay -> the order in `progress`: vendors and prices from the
    Catalogue (once per product), the amount charged through NkapPay (402 when declined), one
    Fulfilment schedule per vendor (503 after the charge leaves the order `paid`); 404 unknown;
    409 unless `created`."""
    raise NotImplementedError("TODO M3: pay_order -- 409 unless created; vendors and prices from the Catalogue, once per product; charge the amount (items + DELIVERY_FEE_FCFA) through payments (402 declined); paid; one schedule per vendor through fulfilment (503 leaves it paid); progress")


@bp.post("/<order_id>/cancel")
def cancel_order(order_id: str):
    """POST /orders/{order_id}/cancel -> the cancelled order, after cancelling its pending or
    preparing schedules through Fulfilment; 404 unknown; 409 unless created/paid/progress."""
    raise NotImplementedError("TODO M3: cancel_order -- 409 unless created/paid/progress; cancel the pending/preparing schedules through fulfilment; cancelled")
