"""The Catalogue's HTTP interface: read-only product and vendor resources."""
from __future__ import annotations

from flask import Blueprint, request

from .db import get_db

bp = Blueprint("catalogue", __name__, url_prefix="/catalogue")


class ApiError(Exception):
    """An error answered as {"detail": message} with the given HTTP status."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def product_json(row) -> dict:
    return {"id": row["id"], "name": row["name"], "kind": row["kind"], "price_fcfa": row["price_fcfa"],
            "vendor_id": row["vendor_id"], "available": bool(row["available"])}


def vendor_json(row) -> dict:
    """`row` must carry the vendor's columns plus `market` (the market's name)."""
    return {"id": row["id"], "name": row["name"], "kind": row["kind"], "phone": row["phone"],
            "opens_at": row["opens_at"], "closes_at": row["closes_at"],
            "market_id": row["market_id"], "market": row["market"]}


@bp.get("/products")
def list_products():
    """GET /catalogue/products[?available=true|false] -> {"products": [...]} sorted by name; 422 on a bad flag."""
    raise NotImplementedError("TODO M2: list_products -- SELECT the products (filter on ?available=true|false, 422 otherwise), ORDER BY name")


@bp.get("/products/<product_id>")
def get_product(product_id: str):
    """GET /catalogue/products/{product_id} -> the product; 404 {"detail": "product <id> not found"}."""
    raise NotImplementedError("TODO M2: get_product -- one product by id, product_json, 404 when unknown")


@bp.get("/vendors/<vendor_id>")
def get_vendor(vendor_id: str):
    """GET /catalogue/vendors/{vendor_id} -> the vendor with its market's name; 404 when unknown."""
    raise NotImplementedError("TODO M2: get_vendor -- one vendor joined with its market's name, vendor_json, 404 when unknown")
