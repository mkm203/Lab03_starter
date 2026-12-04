"""Fulfilment area: the vendors' preparation schedules, one per vendor of a paid order.

Schedules are created by the orders area (pay inserts the rows directly). A schedule's items
are not stored: they are read from the orders area's order_items, filtered by the catalogue's
vendor of each product (COUPLING).
"""
from __future__ import annotations

from flask import Blueprint, request

from .db import ApiError, get_db

bp = Blueprint("fulfilment", __name__, url_prefix="/fulfilment/schedules")
IN_PROGRESS = ("pending", "preparing")


def schedule_json(conn, row) -> dict:
    items = conn.execute("SELECT i.product_id, i.quantity FROM order_items i "                 # COUPLING
                         "JOIN products p ON p.id = i.product_id "
                         "WHERE i.order_id = ? AND p.vendor_id = ? ORDER BY i.position",
                         (row["order_id"], row["vendor_id"])).fetchall()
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
    sql, args = "SELECT * FROM schedules WHERE 1 = 1", []
    if (order_id := request.args.get("order_id")) is not None:
        sql, args = sql + " AND order_id = ?", args + [order_id]
    if (progress := request.args.get("progress")) is not None:
        if progress not in ("true", "false"):
            raise ApiError(422, "progress must be true or false")
        sql += f" AND status {'IN' if progress == 'true' else 'NOT IN'} ('pending', 'preparing')"
    conn = get_db()
    rows = conn.execute(sql + " ORDER BY created DESC, id", args).fetchall()
    return {"schedules": [schedule_json(conn, r) for r in rows]}


@bp.get("/<schedule_id>")
def get_schedule(schedule_id: str):
    conn = get_db()
    return schedule_json(conn, load_schedule(conn, schedule_id))


@bp.post("/<schedule_id>/cancel")
def cancel_schedule(schedule_id: str):
    conn = get_db()
    row = load_schedule(conn, schedule_id)
    if row["status"] not in IN_PROGRESS:
        raise ApiError(409, f"schedule {schedule_id} is {row['status']}: only a pending or "
                            "preparing schedule can be cancelled")
    with conn:
        conn.execute("UPDATE schedules SET status = 'cancelled' WHERE id = ?", (schedule_id,))
    return schedule_json(conn, load_schedule(conn, schedule_id))
