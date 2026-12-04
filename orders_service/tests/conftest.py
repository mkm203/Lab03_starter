"""The Orders service's own fixtures: fake ports instead of the other services.

Nothing outside orders_service/ is needed (it is tested alone): the fakes hold just enough of
the Catalogue, Fulfilment and NkapPay to answer for the seed orders.
"""
from __future__ import annotations

import uuid
from collections import Counter
from datetime import datetime, timezone

import pytest

from orders_service import create_app
from orders_service.adapters import DependencyError

NS = uuid.UUID("d1cce882-99bb-55b1-97aa-5f2687cef882")
FROZEN = datetime(2026, 10, 6, 9, 0, tzinfo=timezone.utc)
CLARISSE = "a81e1a66-05c9-5a46-902c-5bfc40cc2806"
ARNAUD = "92907a75-96a5-5f0a-9a87-584017c3f93d"
KEVIN = "21dda6b1-1d2f-5a7b-86f7-4ada790da37b"
NDOLE_PLANTAIN = "c0179be2-e631-5719-aa93-d6b2389c37b9"
BAR_FRAIS = "bb130fbd-ac32-567d-9d0d-c5818603461c"
SUZANNE, KAMENI, PALACE, WOURI = ("7c737e75-653f-5210-b357-ab642d777bf6", "56083e36-597c-57f3-a306-be1551638285",
                                  "5105fb95-fd81-5b5e-8058-dc56fc1d7546", "1d5dd921-dc5f-5a5d-980c-a443729ab6cc")
UNKNOWN = "00000000-0000-4000-8000-000000000000"

PRODUCTS = {pid: {"id": pid, "name": name, "price_fcfa": price, "vendor_id": vendor, "available": available}
            for pid, name, price, vendor, available in [
                (NDOLE_PLANTAIN, "Ndolè plantain", 1500, SUZANNE, True),
                ("a0f14a51-3836-513c-9ff8-6a4d2a0ca5d0", "Régime de plantain", 2500, KAMENI, True),
                ("80be678c-70d9-5aa5-bf08-fc87eb8c0443", "Poulet DG", 3500, PALACE, True),
                ("b0a29769-49bb-55f0-ba25-71bc912cf8d2", "Tomates", 900, KAMENI, True),
                ("ea2f6082-e5a4-5f12-9731-2d5ef06694f7", "Piment", 300, KAMENI, True),
                ("997379ed-830b-5a58-9ea8-03c60a713afe", "Eru et water-fufu", 1200, SUZANNE, True),
                ("4da11d06-a2e6-5f3d-90c1-453d1294c840", "Poisson braisé et miondo", 6000, PALACE, True),
                ("f0179296-aacb-511a-8021-8854637c4232", "Koki et plantain", 800, SUZANNE, True),
                (BAR_FRAIS, "Bar frais", 3500, WOURI, False)]}
VENDORS = {SUZANNE: ("Chez Maman Suzanne", "Marché de Mboppi"), KAMENI: ("Ets. Kameni Fruits & Légumes", "Marché Sandaga"),
           PALACE: ("Ndolè Palace", "Marché de Bonamoussadi"), WOURI: ("La Poissonnerie du Wouri", "Marché Sandaga")}


class FakeCatalogue:
    def __init__(self):
        self.asked: list[str] = []

    def get_product(self, product_id):
        self.asked.append(product_id)
        return PRODUCTS.get(product_id)

    def get_vendor(self, vendor_id):
        name, market = VENDORS[vendor_id]
        return {"id": vendor_id, "name": name, "market": market}


class FakeFulfilment:
    def __init__(self, down: bool = False):
        self.down = down
        self.schedules = [{"id": f"seed-{n}", "order_id": o, "vendor_id": v, "status": s} for n, (o, v, s) in enumerate([
            (ARNAUD, PALACE, "pending"), ("5a21a138-63f7-53c4-bdad-49047e8cc742", KAMENI, "preparing"),
            (KEVIN, SUZANNE, "collected")])]
        self.created: list[tuple] = []

    def create_schedule(self, order_id, vendor_id, items):
        if self.down:
            raise DependencyError("fulfilment", "ConnectionError on POST /fulfilment/schedules")
        self.created.append((order_id, vendor_id, items))
        schedule = {"id": f"new-{len(self.created)}", "order_id": order_id, "vendor_id": vendor_id, "status": "pending"}
        self.schedules.append(schedule)
        return schedule

    def list_schedules(self, order_id):
        return [s for s in self.schedules if s["order_id"] == order_id]

    def cancel_schedule(self, schedule_id):
        schedule = next(s for s in self.schedules if s["id"] == schedule_id)
        schedule["status"] = "cancelled"
        return schedule


class FakePayments:
    def __init__(self):
        self.charges: list[tuple[str, str]] = []

    def charge(self, order_id, phone, amount_fcfa):
        self.charges.append((order_id, phone, amount_fcfa))
        return {"id": f"pay-{len(self.charges)}", "order_id": order_id, "amount_fcfa": amount_fcfa,
                "status": "declined" if phone.endswith("99") else "confirmed",
                "provider_ref": f"NKP-{len(self.charges) + 4:06d}"}


class SequentialIds:
    def __init__(self):
        self.counts: Counter[str] = Counter()

    def __call__(self, kind: str) -> str:
        self.counts[kind] += 1
        return str(uuid.uuid5(NS, f"lab03:{kind}:{self.counts[kind]}"))


@pytest.fixture
def ports():
    return FakeCatalogue(), FakeFulfilment(), FakePayments()


@pytest.fixture
def client(tmp_path, ports):
    catalogue, fulfilment, payments = ports
    return create_app(tmp_path / "orders.db", catalogue=catalogue, fulfilment=fulfilment, payments=payments,
                      clock=lambda: FROZEN, new_id=SequentialIds()).test_client()


def new_order(phone="600123456", product=NDOLE_PLANTAIN):
    return {"items": [{"product_id": product, "quantity": 2}], "delivery": {"quarter": "Akwa", "phone": phone}}
