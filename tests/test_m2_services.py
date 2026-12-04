"""M2 -- three packages with explicit interfaces; they meet only through HTTP adapters."""
import re

import pytest

import check_boundaries
from orders_service.adapters import CatalogueAdapter, DependencyError, FulfilmentAdapter, PaymentsAdapter
from tests.conftest import (BAR_FRAIS, CLARISSE, MAMAN_SUZANNE, NDOLE_PLANTAIN, ROOT, UNKNOWN, DownSession,
                            RecordingSession, build_split, new_order, services_by_name)

pytestmark = pytest.mark.m2
BASE = "http://svc.mboachop.test"


def test_services_meet_only_through_http_adapters():
    assert check_boundaries.find_violations(ROOT) == []
    session = RecordingSession(200, {"id": NDOLE_PLANTAIN})
    assert CatalogueAdapter(BASE + "/", session).get_product(NDOLE_PLANTAIN) == {"id": NDOLE_PLANTAIN}
    session = RecordingSession(201, {"id": "s-1"})
    FulfilmentAdapter(BASE, session).create_schedule(CLARISSE, MAMAN_SUZANNE, [{"product_id": NDOLE_PLANTAIN, "quantity": 2}])
    session2 = RecordingSession(201, {"order_id": CLARISSE, "status": "confirmed"})
    PaymentsAdapter(BASE, session2).charge(CLARISSE, "600123456", 6000)
    sent = [(r["method"], r["url"], r.get("json"), r["timeout"]) for r in session.requests + session2.requests]
    assert sent == [("POST", BASE + "/fulfilment/schedules", {"order_id": CLARISSE, "vendor_id": MAMAN_SUZANNE,
                     "items": [{"product_id": NDOLE_PLANTAIN, "quantity": 2}]}, 2.0),
                    ("POST", BASE + "/payments", {"order_id": CLARISSE, "phone": "600123456", "amount_fcfa": 6000}, 2.0)]
    with pytest.raises(DependencyError, match="unexpected answer on POST /payments"):      # the ACL translates
        PaymentsAdapter(BASE, RecordingSession(201, {"order_id": CLARISSE, "status": "pending"})).charge(
            CLARISSE, "600123456", 6000)


def test_catalogue_service_api(split):
    catalogue = split.client("catalogue")
    assert len(catalogue.get("/catalogue/products").get_json()["products"]) == 12
    assert catalogue.get(f"/catalogue/products/{NDOLE_PLANTAIN}").get_json()["price_fcfa"] == 1500
    assert catalogue.get(f"/catalogue/vendors/{MAMAN_SUZANNE}").get_json()["market"] == "Marché de Mboppi"
    assert catalogue.get(f"/catalogue/products/{UNKNOWN}").status_code == 404


def test_fulfilment_service_api(split):
    fulfilment = split.client("fulfilment")
    body = {"order_id": CLARISSE, "vendor_id": MAMAN_SUZANNE, "items": [{"product_id": NDOLE_PLANTAIN, "quantity": 2}]}
    created = fulfilment.post("/fulfilment/schedules", json=body)
    assert created.status_code == 201
    schedule = created.get_json()
    assert fulfilment.get(f"/fulfilment/schedules?order_id={CLARISSE}").get_json()["schedules"] == [schedule]
    assert fulfilment.post(f"/fulfilment/schedules/{schedule['id']}/cancel").get_json()["status"] == "cancelled"
    assert fulfilment.post(f"/fulfilment/schedules/{schedule['id']}/cancel").status_code == 409


def test_orders_are_created_through_the_catalogue_adapter(split):
    orders = split.client("orders")
    response = orders.post("/orders", json=new_order())
    assert response.status_code == 201
    order = response.get_json()
    assert (order["status"], order["created"], order["delivery"]["quarter"]) == ("created", "2026-10-06T09:00:00Z", "Bonamoussadi")
    assert orders.get("/orders?limit=1").get_json()["orders"] == [order]
    assert split.sessions["catalogue"].calls == [("GET", f"/catalogue/products/{NDOLE_PLANTAIN}")]


@pytest.mark.parametrize("product, detail", [(UNKNOWN, f"items[0]: unknown product {UNKNOWN}"),
                                             (BAR_FRAIS, "items[0]: Bar frais is not available")],
                         ids=["unknown", "unavailable"])
def test_orders_reject_what_the_catalogue_rejects(split, product, detail):
    orders = split.client("orders")
    response = orders.post("/orders", json=new_order(items=[{"product_id": product, "quantity": 1}]))
    assert (response.status_code, response.get_json()) == (422, {"detail": detail})
    assert len(orders.get("/orders?limit=100").get_json()["orders"]) == 6


def test_declared_endpoints_are_the_served_ones(split, catalogue_doc):
    declared = services_by_name(catalogue_doc)
    for name in ("orders", "fulfilment", "catalogue"):
        app = getattr(split, name)
        served = {f"{method} {re.sub(r'<(?:\w+:)?(\w+)>', r'{\1}', rule.rule)}"
                  for rule in app.url_map.iter_rules() if rule.endpoint != "static"
                  for method in rule.methods - {"HEAD", "OPTIONS"}}
        assert served == set(declared[name]["provides-endpoints"]), name
        client = app.test_client()
        for endpoint in served:
            method, path = endpoint.split(" ")
            if method == "GET" and "{" not in path:
                assert client.get(path).status_code < 500, endpoint


def test_unreachable_catalogue_is_503_and_creates_nothing(tmp_path):
    split = build_split(tmp_path, catalogue_session=DownSession())
    orders = split.client("orders")
    response = orders.post("/orders", json=new_order())
    assert response.status_code == 503
    assert response.get_json() == {"detail": f"catalogue unavailable: ConnectionError on GET /catalogue/products/{NDOLE_PLANTAIN}"}
    assert len(orders.get("/orders?limit=100").get_json()["orders"]) == 6
