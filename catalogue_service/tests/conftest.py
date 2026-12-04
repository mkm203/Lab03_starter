"""The Catalogue's own fixtures: nothing outside catalogue_service/ is needed (it is tested alone)."""
from __future__ import annotations

import pytest

from catalogue_service import create_app

NDOLE_PLANTAIN = "c0179be2-e631-5719-aa93-d6b2389c37b9"
BAR_FRAIS = "bb130fbd-ac32-567d-9d0d-c5818603461c"
MAMAN_SUZANNE = "7c737e75-653f-5210-b357-ab642d777bf6"
UNKNOWN = "00000000-0000-4000-8000-000000000000"


@pytest.fixture
def client(tmp_path):
    return create_app(tmp_path / "catalogue.db").test_client()
