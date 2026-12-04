"""Catalogue service: markets, vendors and products, on its own SQLite file (port 9000)."""
from __future__ import annotations

from flask import Flask

from . import api, db


def create_app(db_path) -> Flask:
    """The Catalogue on the SQLite file `db_path`; refuses a file holding other services' tables."""
    app = Flask(__name__)
    app.config.update(DB_PATH=str(db_path), MAX_CONTENT_LENGTH=64 * 1024)
    db.init_db(db_path)
    app.teardown_appcontext(db.close_db)
    app.register_blueprint(api.bp)

    @app.errorhandler(api.ApiError)
    def api_error(error: api.ApiError):
        return {"detail": error.detail}, error.status

    return app
