"""python3 -m orders_service [--port 8000] [--db orders.db] [--catalogue-url ...] [--fulfilment-url ...]
[--payments-url ...]: run the Orders service locally against the other services.
PORT, CATALOGUE_URL, FULFILMENT_URL and PAYMENTS_URL in the environment replace the defaults."""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys

from . import create_app
from .db import SharedDatabaseError
from .adapters import CatalogueAdapter, FulfilmentAdapter, PaymentsAdapter

env = os.environ.get
parser = argparse.ArgumentParser(prog="python3 -m orders_service", description=__doc__)
parser.add_argument("--port", type=int, default=int(env("PORT", "8000")))
parser.add_argument("--db", default="orders.db", help="the Orders service's own SQLite file")
parser.add_argument("--catalogue-url", default=env("CATALOGUE_URL", "http://127.0.0.1:9000"))
parser.add_argument("--fulfilment-url", default=env("FULFILMENT_URL", "http://127.0.0.1:5000"))
parser.add_argument("--payments-url", default=env("PAYMENTS_URL", "http://127.0.0.1:3001"),
                    help="NkapPay (the fake: make run-nkappay)")
args = parser.parse_args()
try:
    app = create_app(args.db, catalogue=CatalogueAdapter(args.catalogue_url),
                     fulfilment=FulfilmentAdapter(args.fulfilment_url), payments=PaymentsAdapter(args.payments_url))
except SharedDatabaseError as exc:
    print(f"error: {exc}", file=sys.stderr)
    sys.exit(2)
except sqlite3.Error as exc:
    print(f"error: cannot use {args.db} as a database: {exc}", file=sys.stderr)
    sys.exit(2)
app.run(host="127.0.0.1", port=args.port)
