"""Fulfilment's own fixtures: nothing outside fulfilment_service/ is needed (it is tested alone)."""
from __future__ import annotations

import uuid
from collections import Counter
from datetime import datetime, timezone

import pytest

from fulfilment_service import create_app

NS = uuid.UUID("d1cce882-99bb-55b1-97aa-5f2687cef882")
FROZEN = datetime(2026, 10, 6, 9, 0, tzinfo=timezone.utc)
ARNAUD = "92907a75-96a5-5f0a-9a87-584017c3f93d"          # schedule pending
FADIMATOU = "5a21a138-63f7-53c4-bdad-49047e8cc742"       # schedule preparing
KEVIN = "21dda6b1-1d2f-5a7b-86f7-4ada790da37b"           # schedule collected
MAMAN_SUZANNE = "7c737e75-653f-5210-b357-ab642d777bf6"
NDOLE_PLANTAIN = "c0179be2-e631-5719-aa93-d6b2389c37b9"
UNKNOWN = "00000000-0000-4000-8000-000000000000"


class SequentialIds:
    def __init__(self):
        self.counts: Counter[str] = Counter()

    def __call__(self, kind: str) -> str:
        self.counts[kind] += 1
        return str(uuid.uuid5(NS, f"lab03:{kind}:{self.counts[kind]}"))


@pytest.fixture
def client(tmp_path):
    return create_app(tmp_path / "fulfilment.db", clock=lambda: FROZEN, new_id=SequentialIds()).test_client()
