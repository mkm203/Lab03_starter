"""Catalogue area: markets, vendors and products (read-only API)."""
from __future__ import annotations

from flask import Blueprint, request

from .db import ApiError, get_db

bp = Blueprint("catalogue", __name__, url_prefix="/catalogue")


def product_json(row) -> dict:
    return {"id": row["id"], "name": row["name"], "kind": row["kind"], "price_fcfa": row["price_fcfa"],
            "vendor_id": row["vendor_id"], "available": bool(row["available"])}


def vendor_json(row) -> dict:
    return {"id": row["id"], "name": row["name"], "kind": row["kind"], "phone": row["phone"],
            "opens_at": row["opens_at"], "closes_at": row["closes_at"],
            "market_id": row["market_id"], "market": row["market"]}


@bp.get("/products")
def list_products():
    available = request.args.get("available")
    sql, args = "SELECT * FROM products", []
    if available is not None:
        if available not in ("true", "false"):
            raise ApiError(422, "available must be true or false")
        sql, args = sql + " WHERE available = ?", [int(available == "true")]
    rows = get_db().execute(sql + " ORDER BY name", args).fetchall()
    return {"products": [product_json(r) for r in rows]}


@bp.get("/products/<product_id>")
def get_product(product_id: str):
    row = get_db().execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if row is None:
        raise ApiError(404, f"product {product_id} not found")
    return product_json(row)


@bp.get("/vendors/<vendor_id>")
def get_vendor(vendor_id: str):
    row = get_db().execute("SELECT v.*, m.name AS market FROM vendors v JOIN markets m ON m.id = v.market_id "
                           "WHERE v.id = ?", (vendor_id,)).fetchone()
    if row is None:
        raise ApiError(404, f"vendor {vendor_id} not found")
    return vendor_json(row)
