"""The Orders service's own SQLite file: orders and their items.

product_id is a plain id (the product lives in the Catalogue); provider_ref keeps NkapPay's
receipt of the confirmed charge, the only thing Orders keeps of a payment.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from flask import current_app, g

TABLES = ("orders", "order_items")
SEED = Path(__file__).with_name("seed")
SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, user_id TEXT, created TEXT NOT NULL,
    status TEXT NOT NULL, quarter TEXT NOT NULL, landmark TEXT, phone TEXT NOT NULL, provider_ref TEXT);
CREATE TABLE IF NOT EXISTS order_items (order_id TEXT NOT NULL REFERENCES orders (id),
    position INTEGER NOT NULL, product_id TEXT NOT NULL, quantity INTEGER NOT NULL, note TEXT,
    PRIMARY KEY (order_id, position));
"""


class SharedDatabaseError(RuntimeError):
    """The file holds tables another service owns: the service refuses to start on it."""


def connect(path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def check_ownership(conn: sqlite3.Connection) -> None:
    """Refuse a file that holds tables this service does not own (database per service)."""
    # TODO M3: refuse a database file that holds tables this service does not own: read the
    # table names from sqlite_master, ignore the sqlite_* ones, compare them with TABLES and
    # raise SharedDatabaseError("<service> refuses this database: it holds tables ... does not
    # own: a, b") naming the foreign tables in alphabetical order (manual, section 3.4).
    # Until then the service starts on ANY file -- even the monolith's.
    return None


def init_db(path) -> None:
    """Check ownership, create the tables if missing, load the seed into an empty database."""
    conn = connect(path)
    try:
        check_ownership(conn)
        conn.executescript(SCHEMA)
        if conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0:
            with conn:
                _seed(conn)
    finally:
        conn.close()


def _seed(conn: sqlite3.Connection) -> None:
    load = lambda name: json.loads((SEED / f"{name}.json").read_text(encoding="utf-8"))  # noqa: E731
    receipts = {p["order_id"]: p["provider_ref"] for p in load("payments") if p["status"] == "confirmed"}
    for o in load("orders"):
        d = o["delivery"]
        conn.execute("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                     (o["id"], o.get("user_id"), o["created"], o["status"], d["quarter"], d.get("landmark"),
                      d["phone"], receipts.get(o["id"])))
        conn.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?)",
                         [(o["id"], n, i["product_id"], i["quantity"], i.get("note")) for n, i in enumerate(o["items"])])


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = connect(current_app.config["DB_PATH"])
    return g.db


def close_db(_exc=None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def now_iso() -> str:
    return current_app.config["CLOCK"]().strftime("%Y-%m-%dT%H:%M:%SZ")


def new_id(kind: str) -> str:
    return current_app.config["NEW_ID"](kind)
