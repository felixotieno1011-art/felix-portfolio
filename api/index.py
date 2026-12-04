import os
import sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.database import initialize_database  # noqa: E402
from app.main import PortfolioHandler  # noqa: E402

initialize_database()


# Vercel detects the function by a class literally named `handler` that
# extends BaseHTTPRequestHandler, so copy our routes onto one.
class handler(BaseHTTPRequestHandler):
    pass


for _name, _value in vars(PortfolioHandler).items():
    if not _name.startswith("__"):
        setattr(handler, _name, _value)
