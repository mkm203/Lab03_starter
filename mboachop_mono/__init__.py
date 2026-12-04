"""MboaChop monolith: one Flask application, one SQLite file, four business areas plus a report.

Provided with Lab 3 as the system to decompose; do not modify it. Its tests are in
mboachop_mono/tests (make test-mono).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask import Flask

from . import catalogue, db, fulfilment, orders, payments, reports


def create_app(db_path, *, clock=None, new_id=None, data_dir=None) -> Flask:
    """The monolith on the SQLite file `db_path` (created and seeded when it has no tables).

    `clock()` returns an aware UTC datetime and `new_id(kind)` a UUID string; the tests
    inject fixed ones, production uses the real time and uuid4.
    """
    app = Flask(__name__)
    app.config.update(DB_PATH=str(db_path), MAX_CONTENT_LENGTH=64 * 1024,
                      CLOCK=clock or (lambda: datetime.now(timezone.utc)),
                      NEW_ID=new_id or (lambda kind: str(uuid.uuid4())))
    db.init_db(db_path, data_dir or db.DATA)
    app.teardown_appcontext(db.close_db)
    for blueprint in (catalogue.bp, orders.bp, fulfilment.bp, payments.bp, reports.bp):
        app.register_blueprint(blueprint)

    @app.errorhandler(db.ApiError)
    def api_error(error: db.ApiError):
        return {"detail": error.detail}, error.status

    return app
