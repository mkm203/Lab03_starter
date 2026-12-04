"""M1 -- the service catalogue (services.yaml) and the context map (CONTEXT_MAP.md)."""
import copy
import shutil
import subprocess
import sys

import pytest
import yaml

import validate_services
from tests.conftest import ROOT, services_by_name

pytestmark = pytest.mark.m1


def run_validator(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "validate_services.py"), *args],
                          cwd=ROOT, capture_output=True, text=True)


def test_validator_accepts_the_catalogue_and_the_map():
    result = run_validator()
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.startswith("services.yaml: valid -- 4 services, 8 tables")
    assert "CONTEXT_MAP.md: valid" in result.stdout


def test_four_services_own_the_eight_tables_between_them(catalogue_doc):
    services = services_by_name(catalogue_doc)
    assert sorted(services) == ["catalogue", "fulfilment", "orders", "payments"]
    assert set(services["orders"]["owns-tables"]) == {"orders", "order_items"}
    assert set(services["fulfilment"]["owns-tables"]) == {"schedules", "schedule_items"}
    assert set(services["catalogue"]["owns-tables"]) == {"markets", "vendors", "products"}
    assert (services["payments"]["owns-tables"], services["payments"]["style"]) == (["payments"], "external")


def test_dependencies_point_upstream_without_a_cycle(catalogue_doc):
    services = services_by_name(catalogue_doc)
    assert sorted(services["orders"]["depends-on"]) == ["catalogue", "fulfilment", "payments"]
    assert all(services[name]["depends-on"] == [] for name in ("catalogue", "fulfilment", "payments"))
    assert validate_services.find_cycle({n: s["depends-on"] for n, s in services.items()}) is None
    assert validate_services.start_order(list(services.values()))[-1] == "orders"


def test_context_map_agrees_with_the_catalogue(catalogue_doc):
    text = (ROOT / "CONTEXT_MAP.md").read_text(encoding="utf-8")
    assert validate_services.check_context_map(text, catalogue_doc["services"]) == []
    without = "\n".join(line for line in text.splitlines()
                        if not (line.startswith("|") and "catalogue" in line.split("|")[1]))
    assert ("services.yaml says orders depends on catalogue, but no row has Upstream catalogue and "
            "Downstream orders") in validate_services.check_context_map(without, catalogue_doc["services"])


def test_validator_rejects_a_table_owned_twice(catalogue_doc, tmp_path):
    broken = copy.deepcopy(catalogue_doc)
    services_by_name(broken)["orders"]["owns-tables"].append("products")
    (tmp_path / "services.yaml").write_text(yaml.safe_dump(broken, sort_keys=False), encoding="utf-8")
    shutil.copy(ROOT / "CONTEXT_MAP.md", tmp_path / "CONTEXT_MAP.md")
    result = run_validator(str(tmp_path / "services.yaml"), "--monolith", str(ROOT / "mboachop_mono" / "schema.sql"))
    assert result.returncode == 1
    assert "  - table products is owned by 2 services: catalogue, orders" in result.stdout.splitlines()
