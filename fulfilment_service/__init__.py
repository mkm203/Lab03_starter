"""Fulfilment service: the vendors' preparation schedules, on its own SQLite file (port 5000)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask import Flask

from . import api, db


def create_app(db_path, *, clock=None, new_id=None) -> Flask:
    """Fulfilment on the SQLite file `db_path`; refuses a file holding other services' tables.

    `clock()` returns an aware UTC datetime and `new_id(kind)` a UUID string (tests fix both).
    """
    app = Flask(__name__)
    app.config.update(DB_PATH=str(db_path), MAX_CONTENT_LENGTH=64 * 1024,
                      CLOCK=clock or (lambda: datetime.now(timezone.utc)),
                      NEW_ID=new_id or (lambda kind: str(uuid.uuid4())))
    db.init_db(db_path)
    app.teardown_appcontext(db.close_db)
    app.register_blueprint(api.bp)

    @app.errorhandler(api.ApiError)
    def api_error(error: api.ApiError):
        return {"detail": error.detail}, error.status

    return app
