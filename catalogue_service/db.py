"""The Catalogue's own SQLite file: markets, vendors, products. No other service opens it."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from flask import current_app, g

TABLES = ("markets", "vendors", "products")
SEED = Path(__file__).with_name("seed")
SCHEMA = """
CREATE TABLE IF NOT EXISTS markets (id TEXT PRIMARY KEY, name TEXT NOT NULL, quarter TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS vendors (id TEXT PRIMARY KEY, market_id TEXT NOT NULL REFERENCES markets (id),
    name TEXT NOT NULL, kind TEXT NOT NULL, phone TEXT NOT NULL, opens_at TEXT NOT NULL, closes_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS products (id TEXT PRIMARY KEY, vendor_id TEXT NOT NULL REFERENCES vendors (id),
    name TEXT NOT NULL, kind TEXT NOT NULL, price_fcfa INTEGER NOT NULL, available INTEGER NOT NULL);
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
        if conn.execute("SELECT COUNT(*) FROM markets").fetchone()[0] == 0:
            with conn:
                _seed(conn)
    finally:
        conn.close()


def _seed(conn: sqlite3.Connection) -> None:
    load = lambda name: json.loads((SEED / f"{name}.json").read_text(encoding="utf-8"))  # noqa: E731
    for m in load("markets"):
        conn.execute("INSERT INTO markets VALUES (?, ?, ?)", (m["id"], m["name"], m["quarter"]))
    for v in load("vendors"):
        conn.execute("INSERT INTO vendors VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (v["id"], v["market_id"], v["name"], v["kind"], v["phone"], v["opensAt"], v["closesAt"]))
    for p in load("products"):
        conn.execute("INSERT INTO products VALUES (?, ?, ?, ?, ?, ?)",
                     (p["id"], p["vendor_id"], p["name"], p["type"], p["priceFcfa"], int(p["available"])))


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = connect(current_app.config["DB_PATH"])
    return g.db


def close_db(_exc=None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()
