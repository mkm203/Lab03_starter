"""Mireille's operations report, rebuilt by API composition: the Orders service's own rows plus
the Catalogue (names, prices, vendors, markets) and Fulfilment (schedule statuses) through
their adapters. format_report is the monolith's, unchanged: the text must not change.
"""
from __future__ import annotations

import re

from flask import Blueprint, Response, request

from .api import DELIVERY_FEE_FCFA, ApiError, ports
from .adapters import DependencyError
from .db import get_db

bp = Blueprint("reports", __name__, url_prefix="/reports")
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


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


def collect_rows(conn, day: str, catalogue, fulfilment) -> list[dict]:
    """The report's orders for `day`, in the shape format_report reads (as the monolith's
    reports.collect_rows): own tables for orders and items, the adapters for the rest.
    One Fulfilment call per order; each product and each vendor asked once."""
    raise NotImplementedError("TODO M3: collect_rows -- own orders of the day + items; names, prices, vendors from the Catalogue; schedule statuses from Fulfilment")


@bp.get("/operations")
def operations_report():
    """GET /reports/operations?date=YYYY-MM-DD -> text/plain, identical to the monolith's; 422 bad date."""
    day = request.args.get("date", "")
    if not DAY.match(day):
        raise ApiError(422, "date must be a day written YYYY-MM-DD")
    catalogue, fulfilment, _ = ports()
    return Response(format_report(day, collect_rows(get_db(), day, catalogue, fulfilment)), mimetype="text/plain")
