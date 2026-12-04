"""The monolith's behaviour: the reference that the three services must preserve."""
import sqlite3

import pytest

from mboachop_mono.tests.conftest import (ARNAUD, BAR_FRAIS, CLARISSE, FADIMATOU, KAMENI, KEVIN,
                                          MAMAN_SUZANNE, NDOLE_PLANTAIN, UNKNOWN, new_order)


# ---------------------------------------------------------------- catalogue
def test_products_are_listed_by_name(client):
    products = client.get("/catalogue/products").get_json()["products"]
    assert len(products) == 12
    assert [p["name"] for p in products][:3] == ["Bar frais", "Beignets-haricot-bouillie", "Eru et water-fufu"]


def test_products_filtered_by_availability(client):
    unavailable = client.get("/catalogue/products?available=false").get_json()["products"]
    assert [p["id"] for p in unavailable] == [BAR_FRAIS]
    assert client.get("/catalogue/products?available=maybe").status_code == 422


def test_product_and_vendor_with_its_market(client):
    product = client.get(f"/catalogue/products/{NDOLE_PLANTAIN}").get_json()
    assert (product["name"], product["price_fcfa"], product["vendor_id"]) == ("Ndolè plantain", 1500, MAMAN_SUZANNE)
    vendor = client.get(f"/catalogue/vendors/{MAMAN_SUZANNE}").get_json()
    assert (vendor["name"], vendor["market"]) == ("Chez Maman Suzanne", "Marché de Mboppi")


def test_unknown_product_and_vendor_are_404(client):
    response = client.get(f"/catalogue/products/{UNKNOWN}")
    assert response.status_code == 404
    assert response.get_json() == {"detail": f"product {UNKNOWN} not found"}
    assert client.get(f"/catalogue/vendors/{UNKNOWN}").status_code == 404


# ---------------------------------------------------------------- orders
def test_orders_newest_first_with_limit_and_offset(client):
    orders = client.get("/orders").get_json()["orders"]
    assert [o["id"] for o in orders][:3] == [KEVIN, FADIMATOU, ARNAUD]
    assert len(orders) == 6
    page = client.get("/orders?limit=2&offset=1").get_json()["orders"]
    assert [o["id"] for o in page] == [FADIMATOU, ARNAUD]


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1", "limit=ten"])
def test_bad_pagination_is_422(client, query):
    response = client.get(f"/orders?{query}")
    assert response.status_code == 422
    assert "must be an integer" in response.get_json()["detail"]


def test_clarisse_order_representation(client):
    order = client.get(f"/orders/{CLARISSE}").get_json()
    assert order["status"] == "created"
    assert order["items"][0] == {"product_id": NDOLE_PLANTAIN, "quantity": 2, "note": "sans piment"}
    assert "note" not in order["items"][1]
    assert order["delivery"]["landmark"] == "derrière le lycée, portail vert"
    assert client.get(f"/orders/{UNKNOWN}").status_code == 404


def test_create_order(client):
    response = client.post("/orders", json=new_order())
    assert response.status_code == 201
    order = response.get_json()
    assert (order["status"], order["created"]) == ("created", "2026-10-06T09:00:00Z")
    assert client.get("/orders?limit=1").get_json()["orders"][0]["id"] == order["id"]


@pytest.mark.parametrize("body, detail", [
    ({"items": [], "delivery": {"quarter": "Akwa", "phone": "600123456"}}, "items: a list of 1 to 50 items is required"),
    (new_order(phone="612"), "delivery.phone: nine digits starting with 6 are required"),
    ({"items": [{"product_id": UNKNOWN, "quantity": 1}], "delivery": {"quarter": "Akwa", "phone": "600123456"}},
     f"items[0]: unknown product {UNKNOWN}"),
    ({"items": [{"product_id": BAR_FRAIS, "quantity": 1}], "delivery": {"quarter": "Akwa", "phone": "600123456"}},
     "items[0]: Bar frais is not available"),
])
def test_invalid_orders_are_422(client, body, detail):
    response = client.post("/orders", json=body)
    assert response.status_code == 422
    assert response.get_json() == {"detail": detail}


def test_pay_charges_and_creates_one_schedule_per_vendor(client):
    response = client.post(f"/orders/{CLARISSE}/pay")
    assert response.status_code == 200
    assert response.get_json()["status"] == "progress"
    schedules = client.get(f"/fulfilment/schedules?order_id={CLARISSE}").get_json()["schedules"]
    assert sorted(s["vendor_id"] for s in schedules) == sorted([MAMAN_SUZANNE, KAMENI])
    assert all(s["status"] == "pending" for s in schedules)
    payments = client.get(f"/payments?order_id={CLARISSE}").get_json()["payments"]
    assert [(p["amount_fcfa"], p["provider_ref"], p["status"]) for p in payments] == [(6000, "NKP-000005", "confirmed")]


def test_declined_payment_is_402_and_changes_nothing_else(client):
    order = client.post("/orders", json=new_order(phone="600000099")).get_json()
    response = client.post(f"/orders/{order['id']}/pay")
    assert response.status_code == 402
    assert response.get_json() == {"detail": "payment declined by NkapPay (NKP-000005)"}
    assert client.get(f"/orders/{order['id']}").get_json()["status"] == "created"
    assert client.get(f"/fulfilment/schedules?order_id={order['id']}").get_json()["schedules"] == []


def test_pay_twice_or_unknown(client):
    assert client.post(f"/orders/{CLARISSE}/pay").status_code == 200
    again = client.post(f"/orders/{CLARISSE}/pay")
    assert again.status_code == 409
    assert again.get_json()["detail"] == f"order {CLARISSE} is progress: only a created order can be paid"
    assert client.post(f"/orders/{UNKNOWN}/pay").status_code == 404


def test_cancel_cancels_the_open_schedules(client):
    response = client.post(f"/orders/{ARNAUD}/cancel")
    assert response.status_code == 200
    assert response.get_json()["status"] == "cancelled"
    schedules = client.get(f"/fulfilment/schedules?order_id={ARNAUD}").get_json()["schedules"]
    assert [s["status"] for s in schedules] == ["cancelled"]


def test_cancel_dispatched_is_409(client):
    response = client.post(f"/orders/{KEVIN}/cancel")
    assert response.status_code == 409
    assert "only a created, paid or in-progress order can be cancelled" in response.get_json()["detail"]


# ---------------------------------------------------------------- fulfilment
def test_schedules_newest_first_and_progress_filter(client):
    schedules = client.get("/fulfilment/schedules").get_json()["schedules"]
    assert [s["order_id"] for s in schedules] == [KEVIN, FADIMATOU, ARNAUD]
    in_progress = client.get("/fulfilment/schedules?progress=true").get_json()["schedules"]
    assert [s["status"] for s in in_progress] == ["preparing", "pending"]


def test_schedule_items_come_from_the_order(client):
    schedule = client.get(f"/fulfilment/schedules?order_id={FADIMATOU}").get_json()["schedules"][0]
    assert [(i["quantity"]) for i in schedule["items"]] == [3, 1]
    assert client.get(f"/fulfilment/schedules/{schedule['id']}").get_json() == schedule


def test_cancel_schedule_rules(client):
    collected = client.get(f"/fulfilment/schedules?order_id={KEVIN}").get_json()["schedules"][0]
    response = client.post(f"/fulfilment/schedules/{collected['id']}/cancel")
    assert response.status_code == 409
    pending = client.get(f"/fulfilment/schedules?order_id={ARNAUD}").get_json()["schedules"][0]
    assert client.post(f"/fulfilment/schedules/{pending['id']}/cancel").get_json()["status"] == "cancelled"
    assert client.post(f"/fulfilment/schedules/{UNKNOWN}/cancel").status_code == 404


# ---------------------------------------------------------------- report, limits, the one database
def test_operations_report_for_the_seed_day(client):
    response = client.get("/reports/operations?date=2026-10-05")
    assert response.status_code == 200
    assert response.mimetype == "text/plain"
    lines = response.get_data(as_text=True).splitlines()
    assert lines[1] == "4 orders | 3 paid for 12 800 FCFA | 2 schedules open"
    assert lines[2] == "07:31  a81e1a66  created     Bonamoussadi    6 000 FCFA  not paid"
    assert len(lines) == 17


def test_operations_report_needs_a_day(client):
    response = client.get("/reports/operations?date=yesterday")
    assert response.status_code == 422
    assert response.get_json() == {"detail": "date must be a day written YYYY-MM-DD"}


def test_body_must_be_a_json_object_and_not_too_large(client):
    assert client.post("/orders", data="[]", content_type="application/json").get_json() == \
        {"detail": "the body must be a JSON object"}
    assert client.post("/orders", data="x" * (65 * 1024), content_type="application/json").status_code == 413


def test_one_file_holds_all_seven_tables(client, tmp_path):
    with sqlite3.connect(tmp_path / "mboachop.db") as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert tables == {"markets", "vendors", "products", "orders", "order_items", "schedules", "payments"}
