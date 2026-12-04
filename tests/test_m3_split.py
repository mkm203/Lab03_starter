"""M3 -- one database per service, and the monolith's behaviour preserved through the adapters."""
import os
import shutil
import subprocess
import sys

import pytest

import catalogue_service
import fulfilment_service
import mboachop_mono
import orders_service
from tests.conftest import (ARNAUD, CLARISSE, KAMENI, KEVIN, MAMAN_SUZANNE, MONOLITH_TABLES, ROOT, SERVICES,
                            new_order, services_by_name, sqlite_tables)

pytestmark = pytest.mark.m3
FACTORIES = {"catalogue": lambda path: catalogue_service.create_app(path),
             "fulfilment": lambda path: fulfilment_service.create_app(path),
             "orders": lambda path: orders_service.create_app(path, catalogue=None, fulfilment=None, payments=None)}


def test_one_database_per_service(split, catalogue_doc, tmp_path):
    owned = services_by_name(catalogue_doc)
    tables = {name: sqlite_tables(tmp_path / f"{name}.db") for name in SERVICES}
    for name in SERVICES:
        assert tables[name] == set(owned[name]["owns-tables"]), name
    assert sum(len(t) for t in tables.values()) == len(set().union(*tables.values()))      # disjoint
    mboachop_mono.create_app(tmp_path / "mboachop.db")
    for name, factory in FACTORIES.items():
        with pytest.raises(RuntimeError, match="refuses this database"):
            factory(tmp_path / "mboachop.db")
    assert sqlite_tables(tmp_path / "mboachop.db") == MONOLITH_TABLES


def test_order_pay_schedule_through_the_adapters(split):
    orders, fulfilment = split.client("orders"), split.client("fulfilment")
    response = orders.post(f"/orders/{CLARISSE}/pay")
    assert (response.status_code, response.get_json()["status"]) == (200, "progress")
    schedules = fulfilment.get(f"/fulfilment/schedules?order_id={CLARISSE}").get_json()["schedules"]
    assert sorted((s["vendor_id"], s["status"], len(s["items"])) for s in schedules) == \
        sorted([(MAMAN_SUZANNE, "pending", 1), (KAMENI, "pending", 1)])
    assert split.sessions["payments"].calls == [("POST", "/payments")]
    charge = split.nkappay.test_client().get("/payments").get_json()["payments"][-1]
    assert (charge["order_id"], charge["amount_fcfa"], charge["provider_ref"]) == (CLARISSE, 6000, "NKP-000005")
    assert split.sessions["fulfilment"].calls.count(("POST", "/fulfilment/schedules")) == 2


def test_declined_payment_creates_no_schedule(split):
    orders = split.client("orders")
    order = orders.post("/orders", json=new_order(phone="600000099")).get_json()
    response = orders.post(f"/orders/{order['id']}/pay")
    assert (response.status_code, response.get_json()) == (402, {"detail": "payment declined by NkapPay (NKP-000005)"})
    assert orders.get(f"/orders/{order['id']}").get_json()["status"] == "created"
    assert split.client("fulfilment").get(f"/fulfilment/schedules?order_id={order['id']}").get_json()["schedules"] == []


def test_cancel_reaches_fulfilment_through_its_adapter(split):
    orders = split.client("orders")
    assert orders.post(f"/orders/{ARNAUD}/cancel").get_json()["status"] == "cancelled"
    schedules = split.client("fulfilment").get(f"/fulfilment/schedules?order_id={ARNAUD}").get_json()["schedules"]
    assert [s["status"] for s in schedules] == ["cancelled"]
    assert orders.post(f"/orders/{KEVIN}/cancel").status_code == 409


def test_operations_report_is_the_monoliths(split, mono):
    orders = split.client("orders")
    for client in (mono, orders):
        client.post(f"/orders/{CLARISSE}/pay")
        client.post(f"/orders/{ARNAUD}/cancel")
    for day in ("2026-10-04", "2026-10-05"):
        expected = mono.get(f"/reports/operations?date={day}").get_data(as_text=True)
        assert orders.get(f"/reports/operations?date={day}").get_data(as_text=True) == expected, day


@pytest.mark.parametrize("service", ["catalogue", "fulfilment", "orders"])
def test_each_service_passes_its_own_tests_alone(service, tmp_path):
    shutil.copytree(ROOT / f"{service}_service", tmp_path / f"{service}_service",
                    ignore=shutil.ignore_patterns("__pycache__", "*.db"))
    (tmp_path / "pytest.ini").write_text("[pytest]\naddopts = -p no:cacheprovider\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", f"{service}_service/tests"],
                            cwd=tmp_path, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout[-1500:]
    assert " passed" in result.stdout.splitlines()[-1]
