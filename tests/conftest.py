"""Shared fixtures. Everything runs IN-PROCESS: no port is opened, no network is used.

The split system is three Flask apps on three temporary SQLite files; the Orders service
reaches the other two (and the NkapPay fake) through its HTTP adapters, whose session is
bound to the other app's Flask test client. The monolith runs beside it on its own file,
with the same frozen clock and the same sequential ids, so both can be compared byte for byte.
"""
from __future__ import annotations

import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import pytest
import requests
import yaml

import catalogue_service
import fulfilment_service
import mboachop_mono
import nkappay_fake
import orders_service
from orders_service.adapters import CatalogueAdapter, FulfilmentAdapter, PaymentsAdapter

ROOT = Path(__file__).resolve().parent.parent
NS = uuid.UUID("d1cce882-99bb-55b1-97aa-5f2687cef882")       # the course namespace
FROZEN = datetime(2026, 10, 6, 9, 0, tzinfo=timezone.utc)
SERVICES = ("orders", "fulfilment", "catalogue")
MONOLITH_TABLES = {"markets", "vendors", "products", "orders", "order_items", "schedules", "payments"}

CLARISSE = "a81e1a66-05c9-5a46-902c-5bfc40cc2806"             # created, items from two vendors
ARNAUD = "92907a75-96a5-5f0a-9a87-584017c3f93d"               # paid, schedule pending
FADIMATOU = "5a21a138-63f7-53c4-bdad-49047e8cc742"            # progress, schedule preparing
KEVIN = "21dda6b1-1d2f-5a7b-86f7-4ada790da37b"                # dispatched, schedule collected
NDOLE_PLANTAIN = "c0179be2-e631-5719-aa93-d6b2389c37b9"       # 1 500 FCFA, Chez Maman Suzanne
REGIME_PLANTAIN = "a0f14a51-3836-513c-9ff8-6a4d2a0ca5d0"      # 2 500 FCFA, Ets. Kameni
BAR_FRAIS = "bb130fbd-ac32-567d-9d0d-c5818603461c"            # not available
MAMAN_SUZANNE = "7c737e75-653f-5210-b357-ab642d777bf6"
KAMENI = "56083e36-597c-57f3-a306-be1551638285"
UNKNOWN = "00000000-0000-4000-8000-000000000000"


class SequentialIds:
    """new_id(kind) -> uuid5(course namespace, "lab03:<kind>:<n>"), one counter per kind."""

    def __init__(self):
        self.counts: Counter[str] = Counter()

    def __call__(self, kind: str) -> str:
        self.counts[kind] += 1
        return str(uuid.uuid5(NS, f"lab03:{kind}:{self.counts[kind]}"))


class FlaskResponse:
    """The two things an adapter reads from a response: status_code and json()."""

    def __init__(self, response):
        self.status_code = response.status_code
        self._json = response.get_json(silent=True)

    def json(self):
        return self._json


class FlaskSession:
    """An adapter session whose request() goes to a Flask app's test client (no socket)."""

    def __init__(self, app):
        self.client = app.test_client()
        self.calls: list[tuple[str, str]] = []

    def request(self, method, url, params=None, json=None, timeout=None):
        parts = urlsplit(url)
        self.calls.append((method, parts.path))
        response = self.client.open(parts.path, method=method, query_string=params, json=json)
        return FlaskResponse(response)


class RecordingSession:
    """Records every request and answers with a canned (status, body)."""

    class Response:
        def __init__(self, status, body):
            self.status_code, self._body = status, body

        def json(self):
            return self._body

    def __init__(self, status=200, body=None):
        self.status, self.body = status, body if body is not None else {}
        self.requests: list[dict] = []

    def request(self, method, url, **kwargs):
        self.requests.append({"method": method, "url": url, **kwargs})
        return self.Response(self.status, self.body)


class DownSession:
    """A session whose service is not running: every request raises ConnectionError."""

    def __init__(self):
        self.attempts = 0

    def request(self, method, url, **kwargs):
        self.attempts += 1
        raise requests.exceptions.ConnectionError(f"connection refused: {method} {url}")


@dataclass
class Split:
    catalogue: object
    fulfilment: object
    orders: object
    nkappay: object
    sessions: dict

    def client(self, name: str):
        return getattr(self, name).test_client()


def build_split(folder: Path, *, ids=None, catalogue_session=None, fulfilment_session=None,
                payments_session=None) -> Split:
    """The three services on folder/<name>.db, Orders wired to the others through its adapters."""
    ids = ids or SequentialIds()
    catalogue = catalogue_service.create_app(folder / "catalogue.db")
    fulfilment = fulfilment_service.create_app(folder / "fulfilment.db", clock=lambda: FROZEN, new_id=ids)
    nkappay = nkappay_fake.create_app(ROOT / "data" / "payments.json", new_id=ids)
    sessions = {"catalogue": catalogue_session or FlaskSession(catalogue),
                "fulfilment": fulfilment_session or FlaskSession(fulfilment),
                "payments": payments_session or FlaskSession(nkappay)}
    orders = orders_service.create_app(
        folder / "orders.db",
        catalogue=CatalogueAdapter("http://catalogue.mboachop.test", sessions["catalogue"]),
        fulfilment=FulfilmentAdapter("http://fulfilment.mboachop.test", sessions["fulfilment"]),
        payments=PaymentsAdapter("http://nkappay.mboachop.test", sessions["payments"]),
        clock=lambda: FROZEN, new_id=ids)
    return Split(catalogue, fulfilment, orders, nkappay, sessions)


@pytest.fixture
def split(tmp_path):
    return build_split(tmp_path)


@pytest.fixture
def mono(tmp_path):
    """The monolith on its own file (mboachop.db), same frozen clock, same sequential ids."""
    return mboachop_mono.create_app(tmp_path / "mboachop.db", clock=lambda: FROZEN,
                                    new_id=SequentialIds()).test_client()


@pytest.fixture
def catalogue_doc():
    """services.yaml as parsed YAML (the student's M1 deliverable)."""
    return yaml.safe_load((ROOT / "services.yaml").read_text(encoding="utf-8"))


def services_by_name(doc) -> dict[str, dict]:
    return {s["name"]: s for s in (doc or {}).get("services") or [] if isinstance(s, dict)}


def sqlite_tables(path: Path) -> set[str]:
    import sqlite3
    with sqlite3.connect(path) as conn:
        return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
                if not r[0].startswith("sqlite_")}


def new_order(phone: str = "600123456", items=None) -> dict:
    return {"items": items or [{"product_id": NDOLE_PLANTAIN, "quantity": 2, "note": "sans piment"}],
            "delivery": {"quarter": "Bonamoussadi", "landmark": "derrière le lycée, portail vert", "phone": phone}}
