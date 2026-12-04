"""Orders service: orders and their items on its own SQLite file (port 8000); everything else
through the adapters it is given (Catalogue, Fulfilment, NkapPay)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from flask import Flask

from . import api, db, report
from .adapters import DependencyError


def create_app(db_path, *, catalogue, fulfilment, payments, clock=None, new_id=None) -> Flask:
    """Orders on the SQLite file `db_path`, talking to the other services through the three
    adapters (objects with the methods of adapters.CatalogueAdapter, FulfilmentAdapter and
    PaymentsAdapter). Refuses a file holding other services' tables."""
    app = Flask(__name__)
    app.config.update(DB_PATH=str(db_path), MAX_CONTENT_LENGTH=64 * 1024,
                      CLOCK=clock or (lambda: datetime.now(timezone.utc)),
                      NEW_ID=new_id or (lambda kind: str(uuid.uuid4())))
    app.extensions["orders_ports"] = {"catalogue": catalogue, "fulfilment": fulfilment, "payments": payments}
    db.init_db(db_path)
    app.teardown_appcontext(db.close_db)
    app.register_blueprint(api.bp)
    app.register_blueprint(report.bp)

    @app.errorhandler(api.ApiError)
    def api_error(error: api.ApiError):
        return {"detail": error.detail}, error.status

    @app.errorhandler(DependencyError)
    def dependency_error(error: DependencyError):
        return {"detail": str(error)}, 503

    return app
