"""Fulfilment's own SQLite file: schedules and the items each vendor must prepare.

order_id, vendor_id and product_id are plain ids here: the rows they name live in other
services, so there is no foreign key to them (the id stays, the constraint goes).
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from flask import current_app, g

TABLES = ("schedules", "schedule_items")
SEED = Path(__file__).with_name("seed")
SCHEMA = """
CREATE TABLE IF NOT EXISTS schedules (id TEXT PRIMARY KEY, order_id TEXT NOT NULL, vendor_id TEXT NOT NULL,
    status TEXT NOT NULL, created TEXT NOT NULL, scheduled_for TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS schedule_items (schedule_id TEXT NOT NULL REFERENCES schedules (id),
    position INTEGER NOT NULL, product_id TEXT NOT NULL, quantity INTEGER NOT NULL,
    PRIMARY KEY (schedule_id, position));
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
        if conn.execute("SELECT COUNT(*) FROM schedules").fetchone()[0] == 0:
            with conn:
                _seed(conn)
    finally:
        conn.close()


def _seed(conn: sqlite3.Connection) -> None:
    for s in json.loads((SEED / "schedules.json").read_text(encoding="utf-8")):
        conn.execute("INSERT INTO schedules VALUES (?, ?, ?, ?, ?, ?)",
                     (s["id"], s["order_id"], s["vendor_id"], s["status"], s["created"], s["scheduled_for"]))
        conn.executemany("INSERT INTO schedule_items VALUES (?, ?, ?, ?)",
                         [(s["id"], n, i["product_id"], i["quantity"]) for n, i in enumerate(s["items"])])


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
