"""Fixtures of the monolith's own tests: a fresh SQLite file per test, a frozen clock, fixed ids."""
from __future__ import annotations

import uuid
from collections import Counter
from datetime import datetime, timezone

import pytest

from mboachop_mono import create_app

NS = uuid.UUID("d1cce882-99bb-55b1-97aa-5f2687cef882")      # the course namespace
FROZEN = datetime(2026, 10, 6, 9, 0, tzinfo=timezone.utc)

CLARISSE = "a81e1a66-05c9-5a46-902c-5bfc40cc2806"            # created, two vendors
ARNAUD = "92907a75-96a5-5f0a-9a87-584017c3f93d"              # paid, schedule pending
FADIMATOU = "5a21a138-63f7-53c4-bdad-49047e8cc742"           # progress, schedule preparing
KEVIN = "21dda6b1-1d2f-5a7b-86f7-4ada790da37b"               # dispatched, schedule collected
NDOLE_PLANTAIN = "c0179be2-e631-5719-aa93-d6b2389c37b9"      # 1 500 FCFA, Chez Maman Suzanne
BAR_FRAIS = "bb130fbd-ac32-567d-9d0d-c5818603461c"           # not available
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


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path / "mboachop.db", clock=lambda: FROZEN, new_id=SequentialIds())
    return app.test_client()


def new_order(phone: str = "600123456", **extra) -> dict:
    return {"items": [{"product_id": NDOLE_PLANTAIN, "quantity": 2, "note": "sans piment"}],
            "delivery": {"quarter": "Bonamoussadi", "landmark": "derrière le lycée, portail vert",
                         "phone": phone}, **extra}
