"""The monolith's single SQLite file: schema, seed data, one connection per request."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from flask import current_app, g

SCHEMA = Path(__file__).with_name("schema.sql")
DATA = Path(__file__).resolve().parent.parent / "data"


class ApiError(Exception):
    """An error answered as {"detail": message} with the given HTTP status."""

    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def connect(path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db() -> sqlite3.Connection:
    """The request's connection to THE database (every area uses the same one)."""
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


def init_db(path, data_dir=DATA) -> None:
    """Create the seven tables and load the seed data, unless the file already has them."""
    conn = connect(path)
    try:
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'orders'").fetchone() is None:
            conn.executescript(SCHEMA.read_text(encoding="utf-8"))
            with conn:
                _seed(conn, Path(data_dir))
    finally:
        conn.close()


def _load(data_dir: Path, name: str) -> list[dict]:
    return json.loads((data_dir / f"{name}.json").read_text(encoding="utf-8"))


def _seed(conn: sqlite3.Connection, data_dir: Path) -> None:
    for m in _load(data_dir, "markets"):
        conn.execute("INSERT INTO markets VALUES (?, ?, ?)", (m["id"], m["name"], m["quarter"]))
    for v in _load(data_dir, "vendors"):
        conn.execute("INSERT INTO vendors VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (v["id"], v["market_id"], v["name"], v["kind"], v["phone"], v["opensAt"], v["closesAt"]))
    for p in _load(data_dir, "products"):
        conn.execute("INSERT INTO products VALUES (?, ?, ?, ?, ?, ?)",
                     (p["id"], p["vendor_id"], p["name"], p["type"], p["priceFcfa"], int(p["available"])))
    for o in _load(data_dir, "orders"):
        d = o["delivery"]
        conn.execute("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (o["id"], o.get("user_id"), o["created"], o["status"], d["quarter"], d.get("landmark"), d["phone"]))
        for position, item in enumerate(o["items"]):
            conn.execute("INSERT INTO order_items VALUES (?, ?, ?, ?, ?)",
                         (o["id"], position, item["product_id"], item["quantity"], item.get("note")))
    for s in _load(data_dir, "schedules"):        # the file's items are ignored: see fulfilment.py
        conn.execute("INSERT INTO schedules VALUES (?, ?, ?, ?, ?, ?)",
                     (s["id"], s["order_id"], s["vendor_id"], s["status"], s["created"], s["scheduled_for"]))
    for p in _load(data_dir, "payments"):
        conn.execute("INSERT INTO payments VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (p["id"], p["order_id"], p["phone"], p["amount_fcfa"], p["status"], p["provider_ref"], p["created"]))
