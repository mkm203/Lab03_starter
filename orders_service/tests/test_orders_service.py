"""The Orders service on its own, with fake ports in place of the other services."""
import sqlite3

import pytest

from orders_service import create_app
from orders_service.db import SharedDatabaseError
from orders_service.tests.conftest import (ARNAUD, BAR_FRAIS, CLARISSE, KAMENI, KEVIN, NDOLE_PLANTAIN, SUZANNE,
                                           UNKNOWN, FakeCatalogue, FakeFulfilment, FakePayments, new_order)

SEED_DAY_REPORT = """\
MboaChop operations report -- 2026-10-05 (UTC)
4 orders | 3 paid for 12 800 FCFA | 2 schedules open
07:31  a81e1a66  created     Bonamoussadi    6 000 FCFA  not paid
       Chez Maman Suzanne, Marché de Mboppi -- no schedule
         2 x Ndolè plantain
       Ets. Kameni Fruits & Légumes, Marché Sandaga -- no schedule
         1 x Régime de plantain
07:40  92907a75  paid        Akwa Nord       4 000 FCFA  NKP-000002
       Ndolè Palace, Marché de Bonamoussadi -- pending
         1 x Poulet DG
08:05  5a21a138  progress    Bonabéri        3 500 FCFA  NKP-000003
       Ets. Kameni Fruits & Légumes, Marché Sandaga -- preparing
         3 x Tomates
         1 x Piment
08:20  21dda6b1  dispatched  Deïdo           5 300 FCFA  NKP-000004
       Chez Maman Suzanne, Marché de Mboppi -- collected
         4 x Eru et water-fufu
"""


def test_orders_newest_first(client):
    assert [o["id"] for o in client.get("/orders?limit=2&offset=2").get_json()["orders"]][0] == ARNAUD
    assert client.get("/orders?limit=101").status_code == 422


def test_create_asks_the_catalogue_port(client, ports):
    response = client.post("/orders", json=new_order())
    assert response.status_code == 201
    assert client.get(f"/orders/{response.get_json()['id']}").get_json() == response.get_json()
    assert ports[0].asked == [NDOLE_PLANTAIN]


@pytest.mark.parametrize("product, detail", [(UNKNOWN, f"items[0]: unknown product {UNKNOWN}"),
                                             (BAR_FRAIS, "items[0]: Bar frais is not available")],
                         ids=["unknown", "unavailable"])
def test_create_rejects_what_the_catalogue_rejects(client, product, detail):
    response = client.post("/orders", json=new_order(product=product))
    assert (response.status_code, response.get_json()) == (422, {"detail": detail})


def test_pay_charges_then_schedules_one_per_vendor(client, ports):
    _, fulfilment, payments = ports
    response = client.post(f"/orders/{CLARISSE}/pay")
    assert (response.status_code, response.get_json()["status"]) == (200, "progress")
    assert payments.charges == [(CLARISSE, "600123456", 6000)]
    assert [(vendor, [i["quantity"] for i in items]) for _, vendor, items in fulfilment.created] == [(SUZANNE, [2]), (KAMENI, [1])]
    assert client.post(f"/orders/{CLARISSE}/pay").status_code == 409


def test_declined_payment_schedules_nothing(client, ports):
    order = client.post("/orders", json=new_order(phone="600000099")).get_json()
    response = client.post(f"/orders/{order['id']}/pay")
    assert (response.status_code, response.get_json()) == (402, {"detail": "payment declined by NkapPay (NKP-000005)"})
    assert ports[1].created == []
    assert client.get(f"/orders/{order['id']}").get_json()["status"] == "created"


def test_fulfilment_down_after_the_charge_leaves_the_order_paid(tmp_path):
    app = create_app(tmp_path / "orders.db", catalogue=FakeCatalogue(), fulfilment=FakeFulfilment(down=True),
                     payments=FakePayments())
    client = app.test_client()
    response = client.post(f"/orders/{CLARISSE}/pay")
    assert response.status_code == 503
    assert response.get_json()["detail"].startswith(f"order {CLARISSE} is paid but its schedules were not all created")
    assert client.get(f"/orders/{CLARISSE}").get_json()["status"] == "paid"


def test_cancel_goes_through_the_fulfilment_port(client, ports):
    assert client.post(f"/orders/{ARNAUD}/cancel").get_json()["status"] == "cancelled"
    assert [s["status"] for s in ports[1].list_schedules(ARNAUD)] == ["cancelled"]
    assert client.post(f"/orders/{KEVIN}/cancel").status_code == 409


def test_operations_report_from_the_ports(client):
    response = client.get("/reports/operations?date=2026-10-05")
    assert response.get_data(as_text=True) == SEED_DAY_REPORT


def test_own_file_only(tmp_path):
    with sqlite3.connect(tmp_path / "other.db") as conn:
        conn.execute("CREATE TABLE products (id TEXT)")
    with pytest.raises(SharedDatabaseError, match="does not own: products"):
        create_app(tmp_path / "other.db", catalogue=FakeCatalogue(), fulfilment=FakeFulfilment(), payments=FakePayments())
