"""python3 -m mboachop_mono [--port 8080] [--db mboachop.db]: run the monolith locally."""
from __future__ import annotations

import argparse

from . import create_app

parser = argparse.ArgumentParser(prog="python3 -m mboachop_mono", description=__doc__)
parser.add_argument("--port", type=int, default=8080)
parser.add_argument("--db", default="mboachop.db", help="SQLite file (created and seeded if new)")
args = parser.parse_args()
create_app(args.db).run(host="127.0.0.1", port=args.port)
