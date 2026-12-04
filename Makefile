# MSA 302 -- Lab 3: Decompose the Monolith
# Usage: make install | test | test-m1 | test-m2 | test-m3 | test-services | test-mono | test-hidden |
#        validate | boundaries | coupling | run-mono | run-catalogue | run-fulfilment | run-nkappay |
#        run-orders | lint | clean
PY ?= python3
PYTEST = $(PY) -m pytest -q --tb=short

.PHONY: install test test-m1 test-m2 test-m3 test-services test-mono test-hidden validate boundaries \
        coupling run-mono run-catalogue run-fulfilment run-nkappay run-orders lint clean

install:
	$(PY) -m pip install -r requirements.txt

test:
	$(PYTEST) tests

test-m1:
	$(PYTEST) -m m1 tests

test-m2:
	$(PYTEST) -m m2 tests

test-m3:
	$(PYTEST) -m m3 tests

test-services:
	$(PYTEST) catalogue_service/tests
	$(PYTEST) fulfilment_service/tests
	$(PYTEST) orders_service/tests

test-mono:
	$(PYTEST) mboachop_mono/tests

test-hidden:
	@if [ -d tests_hidden ]; then $(PYTEST) tests_hidden; \
	else echo "tests_hidden/ is kept by the lecturer (12 code marks are measured with it)"; fi

validate:
	$(PY) validate_services.py

boundaries:
	$(PY) check_boundaries.py

coupling:
	$(PY) coupling_report.py mboachop_mono

run-mono:
	$(PY) -m mboachop_mono --port 8080 --db mboachop.db

run-catalogue:
	$(PY) -m catalogue_service --port 9000 --db catalogue.db

run-fulfilment:
	$(PY) -m fulfilment_service --port 5000 --db fulfilment.db

run-nkappay:
	$(PY) -m nkappay_fake --port 3001

run-orders:
	$(PY) -m orders_service --port 8000 --db orders.db

lint:
	$(PY) -m compileall -q .
	@if $(PY) -c "import pyflakes" 2>/dev/null; then $(PY) -m pyflakes . || true; \
	else echo "pyflakes not installed (optional)"; fi

clean:
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
	find . -name '*.pyc' -delete
	rm -rf .pytest_cache .hypothesis build dist *.egg-info *.db
