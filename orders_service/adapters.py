"""The only door out of the Orders service: one adapter per service it depends on.

Each adapter speaks HTTP through an injected session: requests.Session() in production, a
session bound to the other service's Flask test client (or a fake) in the tests. Nothing
else in orders_service may import an HTTP library or another service.
"""
from __future__ import annotations

from urllib.parse import quote

import requests


class DependencyError(Exception):
    """A dependency could not be reached or broke its contract; the Orders API answers 503."""

    def __init__(self, service: str, reason: str):
        super().__init__(f"{service} unavailable: {reason}")
        self.service = service


class HttpAdapter:
    """One HTTP call per method, through session.request(...), 2 s timeout, no retry."""

    service = "dependency"
    timeout = 2.0

    def __init__(self, base_url: str, session=None):
        self.base_url = base_url.rstrip("/")
        self.session = session if session is not None else requests.Session()

    def _call(self, method: str, path: str, *, expect: tuple[int, ...], json=None, params=None):
        """(status, JSON body or None) if the status is in `expect`, else DependencyError."""
        try:
            response = self.session.request(method, self.base_url + path, params=params,
                                            json=json, timeout=self.timeout)
        except requests.exceptions.RequestException as exc:
            reason = f"{type(exc).__name__} on {method} {path}"
            raise DependencyError(self.service, reason) from exc
        status = response.status_code
        if status not in expect:
            raise DependencyError(self.service, f"HTTP {status} on {method} {path}")
        return status, response.json() if 200 <= status < 300 else None


class CatalogueAdapter(HttpAdapter):
    service = "catalogue"

    def get_product(self, product_id: str) -> dict | None:
        """GET /catalogue/products/{product_id}: the product, or None on 404."""
        raise NotImplementedError("TODO M2: get_product -- self._call GET /catalogue/products/{id}, expect 200 or 404 (None)")

    def get_vendor(self, vendor_id: str) -> dict | None:
        """GET /catalogue/vendors/{vendor_id}: the vendor (with its market), or None on 404."""
        raise NotImplementedError("TODO M2: get_vendor -- self._call GET /catalogue/vendors/{id}, expect 200 or 404 (None)")


class FulfilmentAdapter(HttpAdapter):
    service = "fulfilment"

    def create_schedule(self, order_id: str, vendor_id: str, items: list[dict]) -> dict:
        """POST /fulfilment/schedules {order_id, vendor_id, items}: the new schedule (201)."""
        raise NotImplementedError("TODO M2: create_schedule -- self._call POST /fulfilment/schedules, expect 201")

    def list_schedules(self, order_id: str) -> list[dict]:
        """GET /fulfilment/schedules?order_id=...: the order's schedules, newest first."""
        raise NotImplementedError("TODO M2: list_schedules -- self._call GET /fulfilment/schedules?order_id=, expect 200")

    def cancel_schedule(self, schedule_id: str) -> dict:
        """POST /fulfilment/schedules/{schedule_id}/cancel: the cancelled schedule (200)."""
        raise NotImplementedError("TODO M2: cancel_schedule -- self._call POST /fulfilment/schedules/{id}/cancel, expect 200")


class PaymentsAdapter(HttpAdapter):
    service = "payments"

    def charge(self, order_id: str, phone: str, amount_fcfa: int) -> dict:
        """NkapPay POST /payments {order_id, phone, amount_fcfa}: the charge (201), translated:
        an answer for another order, or neither confirmed nor declined: DependencyError."""
        raise NotImplementedError("TODO M2: charge -- self._call POST /payments {order_id, phone, amount_fcfa}, expect 201; an answer for another order, or neither confirmed nor declined, raises DependencyError")
