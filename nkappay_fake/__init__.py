"""A fake of NkapPay (fictional mobile-money aggregator): POST /payments as in the course's
binding payments contract {order_id, phone, amount_fcfa}. Confirms every charge except when
the phone ends in 99, and echoes the amount.
Used by the tests (in-process) and by `make run-nkappay` (port 3001). Provided; not a service of yours.
"""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

from flask import Flask, request

DATA = Path(__file__).resolve().parent.parent / "data"
PHONE = re.compile(r"^6[0-9]{8}$")


def create_app(seed=DATA / "payments.json", new_id=None) -> Flask:
    """NkapPay holding the charges of `seed` (a JSON list, or None); receipts NKP-000001 onwards."""
    app = Flask(__name__)
    new_id = new_id or (lambda kind: str(uuid.uuid4()))
    charges = [{k: p[k] for k in ("id", "order_id", "amount_fcfa", "status", "provider_ref")}
               for p in (json.loads(Path(seed).read_text(encoding="utf-8")) if seed else [])]

    @app.post("/payments")
    def create_payment():
        body = request.get_json(silent=True)
        if (not isinstance(body, dict) or set(body) != {"order_id", "phone", "amount_fcfa"}
                or not isinstance(body["order_id"], str) or not isinstance(body["phone"], str)
                or not PHONE.match(body["phone"]) or not isinstance(body["amount_fcfa"], int)
                or isinstance(body["amount_fcfa"], bool) or body["amount_fcfa"] < 1):
            return {"detail": "a JSON object with order_id, phone (^6[0-9]{8}$) and amount_fcfa "
                              "(integer >= 1) only is required"}, 422
        charge = {"id": new_id("payment"), "order_id": body["order_id"], "amount_fcfa": body["amount_fcfa"],
                  "status": "declined" if body["phone"].endswith("99") else "confirmed",
                  "provider_ref": f"NKP-{len(charges) + 1:06d}"}
        charges.append(charge)
        return charge, 201

    @app.get("/payments")
    def list_payments():                 # not in the contract: lets tests and humans look
        return {"payments": charges}

    return app
