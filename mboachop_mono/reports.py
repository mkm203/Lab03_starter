"""Mireille's operations report: one SQL query that joins all seven tables (COUPLING)."""
from __future__ import annotations

import re

from flask import Blueprint, Response, request

from .db import ApiError, get_db
from .orders import DELIVERY_FEE_FCFA

bp = Blueprint("reports", __name__, url_prefix="/reports")
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")

REPORT_SQL = """
SELECT o.id, o.created, o.status, o.quarter, i.quantity, p.name AS product, p.price_fcfa,
       v.id AS vendor_id, v.name AS vendor, m.name AS market, s.status AS schedule, pay.provider_ref
FROM orders o
JOIN order_items i ON i.order_id = o.id
JOIN products p ON p.id = i.product_id
JOIN vendors v ON v.id = p.vendor_id
JOIN markets m ON m.id = v.market_id
LEFT JOIN schedules s ON s.order_id = o.id AND s.vendor_id = v.id
LEFT JOIN payments pay ON pay.order_id = o.id AND pay.status = 'confirmed'
WHERE substr(o.created, 1, 10) = ?
ORDER BY o.created, o.id, i.position
"""


def fcfa(amount: int) -> str:
    return f"{amount:,}".replace(",", " ") + " FCFA"


def plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def format_report(day: str, orders: list[dict]) -> str:
    """The report text; `orders` as built by collect_rows (oldest first, vendors in item order)."""
    paid = [o for o in orders if o["provider_ref"]]
    open_schedules = sum(1 for o in orders for v in o["vendors"] if v["schedule"] in ("pending", "preparing"))
    lines = [f"MboaChop operations report -- {day} (UTC)",
             f"{plural(len(orders), 'order')} | {len(paid)} paid for {fcfa(sum(o['total_fcfa'] for o in paid))} "
             f"| {plural(open_schedules, 'schedule')} open"]
    for o in orders:
        lines.append(f"{o['created'][11:16]}  {o['id'][:8]}  {o['status']:<10}  {o['quarter']:<14} "
                     f"{fcfa(o['total_fcfa']):>11}  {o['provider_ref'] or 'not paid'}")
        for v in o["vendors"]:
            lines.append(f"       {v['vendor']}, {v['market']} -- {v['schedule'] or 'no schedule'}")
            lines.extend(f"         {quantity} x {product}" for quantity, product in v["items"])
    return "\n".join(lines) + "\n"


def collect_rows(conn, day: str) -> list[dict]:
    orders: dict[str, dict] = {}
    for r in conn.execute(REPORT_SQL, (day,)):
        order = orders.setdefault(r["id"], {
            "id": r["id"], "created": r["created"], "status": r["status"], "quarter": r["quarter"],
            "total_fcfa": DELIVERY_FEE_FCFA, "provider_ref": r["provider_ref"], "vendors": []})
        order["total_fcfa"] += r["quantity"] * r["price_fcfa"]
        vendor = next((v for v in order["vendors"] if v["id"] == r["vendor_id"]), None)
        if vendor is None:
            vendor = {"id": r["vendor_id"], "vendor": r["vendor"], "market": r["market"],
                      "schedule": r["schedule"], "items": []}
            order["vendors"].append(vendor)
        vendor["items"].append((r["quantity"], r["product"]))
    return list(orders.values())


@bp.get("/operations")
def operations_report():
    day = request.args.get("date", "")
    if not DAY.match(day):
        raise ApiError(422, "date must be a day written YYYY-MM-DD")
    return Response(format_report(day, collect_rows(get_db(), day)), mimetype="text/plain")
