"""The Catalogue service on its own: its API and its database."""
import sqlite3

import pytest

from catalogue_service import create_app
from catalogue_service.db import SharedDatabaseError
from catalogue_service.tests.conftest import BAR_FRAIS, MAMAN_SUZANNE, NDOLE_PLANTAIN, UNKNOWN


def test_products_sorted_by_name_and_filtered(client):
    products = client.get("/catalogue/products").get_json()["products"]
    assert len(products) == 12 and products[0]["name"] == "Bar frais"
    assert [p["id"] for p in client.get("/catalogue/products?available=false").get_json()["products"]] == [BAR_FRAIS]
    assert client.get("/catalogue/products?available=yes").status_code == 422


def test_one_product(client):
    product = client.get(f"/catalogue/products/{NDOLE_PLANTAIN}").get_json()
    assert product == {"id": NDOLE_PLANTAIN, "name": "Ndolè plantain", "kind": "Meal", "price_fcfa": 1500,
                       "vendor_id": MAMAN_SUZANNE, "available": True}


def test_vendor_carries_its_market_name(client):
    vendor = client.get(f"/catalogue/vendors/{MAMAN_SUZANNE}").get_json()
    assert (vendor["name"], vendor["market"], vendor["opens_at"]) == ("Chez Maman Suzanne", "Marché de Mboppi", "06:30")


def test_unknown_ids_are_404(client):
    assert client.get(f"/catalogue/products/{UNKNOWN}").get_json() == {"detail": f"product {UNKNOWN} not found"}
    assert client.get(f"/catalogue/vendors/{UNKNOWN}").status_code == 404


def test_own_file_only(tmp_path):
    with sqlite3.connect(tmp_path / "other.db") as conn:
        conn.execute("CREATE TABLE orders (id TEXT)")
    with pytest.raises(SharedDatabaseError, match="does not own: orders"):
        create_app(tmp_path / "other.db")
    create_app(tmp_path / "catalogue.db")
    assert create_app(tmp_path / "catalogue.db").test_client().get("/catalogue/products").status_code == 200
