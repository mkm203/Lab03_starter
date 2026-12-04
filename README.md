# Lab 3 — Decompose the Monolith (split mboachop_mono)

MSA 302 · Microservice APIs Laboratory · Lab 3 project folder.
MboaChop is a fictional Douala meals-and-produce delivery platform used throughout the course.

## What is in this folder

| Path | Role | You edit it? |
|---|---|---|
| `mboachop_mono/` | the monolith: one Flask app, one SQLite file, seven tables, 27 tests (`make test-mono`) | no |
| `data/` | the monolith's seed data (shared course seed + `payments.json`) | no |
| `services.yaml` | **your service catalogue**: name, owner, style, owns-tables, provides-endpoints, depends-on | **yes (M1)** |
| `CONTEXT_MAP.md` | **your context map**: bounded contexts, relationships, ubiquitous language | **yes (M1)** |
| `catalogue_service/` | **the Catalogue**: markets, vendors, products, on its own file | **yes (M2, M3)** |
| `fulfilment_service/` | **Fulfilment**: schedules and their items, on its own file | **yes (M2, M3)** |
| `orders_service/` | **Orders**: orders and items, `adapters.py` (the only door out), the report | **yes (M2, M3)** |
| `nkappay_fake/` | a fake of NkapPay, the external payment provider (port 3001) | no |
| `validate_services.py` | checks `services.yaml` and `CONTEXT_MAP.md` (`make validate`) | no |
| `check_boundaries.py` | checks the import boundaries between the services (`make boundaries`) | no |
| `coupling_report.py` | measures the monolith's coupling (`make coupling`) | no |
| `tests/` | the visible tests (`make test`, `make test-m1` …); each service also has `<service>/tests/` | no |
| `tests_hidden/` | lecturer only (absent from the starter): the 12 code marks are measured with it | — |

## Commands

```
python3 -m venv .venv && . .venv/bin/activate   # once
make install          # pinned dependencies
make coupling         # what couples the monolith's areas today
make validate         # services.yaml + CONTEXT_MAP.md (M1)
make boundaries       # import boundaries between the three services (M2)
make test             # visible tests;  make test-m1 / test-m2 / test-m3 for one milestone
make test-services    # each service's own tests;  make test-mono: the monolith's tests
bash run_tests.sh     # one PASS/FAIL line per visible test + total, exit 1 on any failure
make run-mono         # the monolith on http://127.0.0.1:8080
make run-catalogue    # then run-fulfilment, run-nkappay, run-orders (ports 9000, 5000, 3001, 8000)
make lint             # compileall (+ pyflakes when installed)
make clean            # remove __pycache__, *.db and friends before zipping
```

## Milestones

* **M1** `services.yaml` accepted by `validate_services.py`, and `CONTEXT_MAP.md` — `make test-m1`
* **M2** three packages with explicit interfaces; they meet only through `orders_service/adapters.py`
  (import-boundary test) — `make test-m2`
* **M3** one database per service (each refuses a file holding another service's tables);
  pay, cancel and Mireille's report through the adapters, identical to the monolith — `make test-m3`

Submission: `make clean`, then zip this folder as `Lab03_<MATRICULE>.zip` together with your
report (`REPORT.md` or PDF, 1–2 pages). Everything else is in the lab manual.
