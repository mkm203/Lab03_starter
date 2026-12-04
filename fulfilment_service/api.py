"""Fulfilment's HTTP interface: schedules, one per vendor of a paid order.

POST /fulfilment/schedules is new: in the monolith the orders area inserted schedule rows
itself; here the Orders service asks, and Fulfilment keeps its own copy of the items.
"""
from __future__ import annotations

from datetime import datetime

from flask import Blueprint, request

from .db import get_db, new_id, now_iso

bp = Blueprint("fulfilment", __name__, url_prefix="/fulfilment/schedules")
IN_PROGRESS = ("pending", "preparing")


class ApiError(Exception):
    """An error answered as {"detail": message} with the given HTTP status."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def validate_schedule(payload) -> dict:
    """Check a POST /fulfilment/schedules body (the binding ScheduleOrderSchema); raise ApiError(422)."""
    if not isinstance(payload, dict):
        raise ApiError(422, "the body must be a JSON object")
    unknown = sorted(set(payload) - {"order_id", "vendor_id", "items", "scheduled_for"})
    if unknown:
        raise ApiError(422, f"unknown field {unknown[0]}")
    for key in ("order_id", "vendor_id"):
        if not isinstance(payload.get(key), str) or not payload[key]:
            raise ApiError(422, f"{key}: a string is required")
    items = payload.get("items")
    if not isinstance(items, list) or not 1 <= len(items) <= 50:
        raise ApiError(422, "items: a list of 1 to 50 items is required")
    for n, item in enumerate(items):
        if not isinstance(item, dict) or set(item) - {"product_id", "quantity"}:
            raise ApiError(422, f"items[{n}]: an object with product_id and quantity only is required")
        if not isinstance(item.get("product_id"), str):
            raise ApiError(422, f"items[{n}].product_id: a string is required")
        quantity = item.get("quantity")
        if not isinstance(quantity, int) or isinstance(quantity, bool) or not 1 <= quantity <= 100:
            raise ApiError(422, f"items[{n}].quantity: an integer from 1 to 100 is required")
    when = payload.get("scheduled_for")
    if when is not None:
        try:
            ok = isinstance(when, str) and when.endswith("Z") and datetime.fromisoformat(when) is not None
        except ValueError:
            ok = False
        if not ok:
            raise ApiError(422, "scheduled_for: an ISO 8601 UTC time ending in Z is required")
    return payload


def schedule_json(conn, row) -> dict:
    items = conn.execute("SELECT product_id, quantity FROM schedule_items WHERE schedule_id = ? "
                         "ORDER BY position", (row["id"],)).fetchall()
    return {"id": row["id"], "created": row["created"], "status": row["status"],
            "order_id": row["order_id"], "vendor_id": row["vendor_id"],
            "items": [{"product_id": i["product_id"], "quantity": i["quantity"]} for i in items],
            "scheduled_for": row["scheduled_for"]}


def load_schedule(conn, schedule_id: str):
    row = conn.execute("SELECT * FROM schedules WHERE id = ?", (schedule_id,)).fetchone()
    if row is None:
        raise ApiError(404, f"schedule {schedule_id} not found")
    return row


@bp.get("")
def list_schedules():
    """GET /fulfilment/schedules[?order_id=...][&progress=true|false] -> {"schedules": [...]}, newest first."""
    raise NotImplementedError("TODO M2: list_schedules -- filters order_id and progress, newest first, schedule_json")


@bp.post("")
def create_schedule():
    """POST /fulfilment/schedules {order_id, vendor_id, items, scheduled_for?} -> 201 the schedule (pending)."""
    raise NotImplementedError("TODO M2: create_schedule -- validate_schedule, INSERT the schedule (pending) and its items, 201")


@bp.get("/<schedule_id>")
def get_schedule(schedule_id: str):
    """GET /fulfilment/schedules/{schedule_id} -> the schedule; 404 when unknown."""
    raise NotImplementedError("TODO M2: get_schedule -- load_schedule then schedule_json")


@bp.post("/<schedule_id>/cancel")
def cancel_schedule(schedule_id: str):
    """POST /fulfilment/schedules/{schedule_id}/cancel -> the cancelled schedule; 404; 409 unless pending/preparing."""
    raise NotImplementedError("TODO M2: cancel_schedule -- 409 unless pending or preparing, else status cancelled")
