"""python3 -m nkappay_fake [--port 3001]: run the NkapPay fake locally.
PORT in the environment replaces the default port."""
from __future__ import annotations

import argparse
import os

from . import create_app

parser = argparse.ArgumentParser(prog="python3 -m nkappay_fake", description=__doc__)
parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "3001")))
args = parser.parse_args()
create_app().run(host="127.0.0.1", port=args.port)
