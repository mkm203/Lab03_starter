"""The Fulfilment service on its own: schedules, their items and their rules."""
import sqlite3

import pytest

from fulfilment_service import create_app
from fulfilment_service.db import SharedDatabaseError
from fulfilment_service.tests.conftest import (ARNAUD, FADIMATOU, KEVIN, MAMAN_SUZANNE, NDOLE_PLANTAIN,
                                               UNKNOWN)

NEW = {"order_id": "a81e1a66-05c9-5a46-902c-5bfc40cc2806", "vendor_id": MAMAN_SUZANNE,
       "items": [{"product_id": NDOLE_PLANTAIN, "quantity": 2}]}


def test_seed_schedules_newest_first_with_filters(client):
    assert [s["order_id"] for s in client.get("/fulfilment/schedules").get_json()["schedules"]] == [KEVIN, FADIMATOU, ARNAUD]
    assert [s["status"] for s in client.get("/fulfilment/schedules?progress=true").get_json()["schedules"]] == ["preparing", "pending"]
    assert [s["status"] for s in client.get(f"/fulfilment/schedules?order_id={KEVIN}").get_json()["schedules"]] == ["collected"]


def test_items_are_fulfilments_own_copy(client):
    schedule = client.get(f"/fulfilment/schedules?order_id={FADIMATOU}").get_json()["schedules"][0]
    assert [i["quantity"] for i in schedule["items"]] == [3, 1]
    assert client.get(f"/fulfilment/schedules/{schedule['id']}").get_json() == schedule


def test_create_schedule(client):
    response = client.post("/fulfilment/schedules", json=NEW)
    assert response.status_code == 201
    created = response.get_json()
    assert (created["status"], created["created"], created["scheduled_for"]) == ("pending", "2026-10-06T09:00:00Z", "2026-10-06T09:00:00Z")
    assert created["items"] == NEW["items"]
    assert client.get(f"/fulfilment/schedules/{created['id']}").get_json() == created


@pytest.mark.parametrize("body, detail", [
    ([], "the body must be a JSON object"),
    ({**NEW, "colour": "red"}, "unknown field colour"),
    ({**NEW, "items": []}, "items: a list of 1 to 50 items is required"),
    ({**NEW, "items": [{"product_id": NDOLE_PLANTAIN, "quantity": 0}]}, "items[0].quantity: an integer from 1 to 100 is required"),
    ({**NEW, "scheduled_for": "tomorrow"}, "scheduled_for: an ISO 8601 UTC time ending in Z is required"),
], ids=["not-an-object", "unknown-field", "no-items", "quantity-0", "bad-time"])
def test_invalid_schedules_are_422(client, body, detail):
    response = client.post("/fulfilment/schedules", json=body)
    assert (response.status_code, response.get_json()) == (422, {"detail": detail})


def test_cancel_rules(client):
    pending = client.get(f"/fulfilment/schedules?order_id={ARNAUD}").get_json()["schedules"][0]
    assert client.post(f"/fulfilment/schedules/{pending['id']}/cancel").get_json()["status"] == "cancelled"
    again = client.post(f"/fulfilment/schedules/{pending['id']}/cancel")
    assert again.status_code == 409 and "is cancelled" in again.get_json()["detail"]
    assert client.post(f"/fulfilment/schedules/{UNKNOWN}/cancel").status_code == 404


def test_own_file_only(tmp_path):
    with sqlite3.connect(tmp_path / "other.db") as conn:
        conn.execute("CREATE TABLE order_items (order_id TEXT)")
    with pytest.raises(SharedDatabaseError, match="does not own: order_items"):
        create_app(tmp_path / "other.db")
