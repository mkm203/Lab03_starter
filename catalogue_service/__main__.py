"""python3 -m catalogue_service [--port 9000] [--db catalogue.db]: run the Catalogue locally.
PORT in the environment replaces the default port."""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys

from . import create_app
from .db import SharedDatabaseError

parser = argparse.ArgumentParser(prog="python3 -m catalogue_service", description=__doc__)
parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "9000")))
parser.add_argument("--db", default="catalogue.db", help="the Catalogue's own SQLite file")
args = parser.parse_args()
try:
    app = create_app(args.db)
except SharedDatabaseError as exc:
    print(f"error: {exc}", file=sys.stderr)
    sys.exit(2)
except sqlite3.Error as exc:
    print(f"error: cannot use {args.db} as a database: {exc}", file=sys.stderr)
    sys.exit(2)
app.run(host="127.0.0.1", port=args.port)
