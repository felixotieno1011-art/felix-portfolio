import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.database import initialize_database  # noqa: E402
from app.main import PortfolioHandler  # noqa: E402

initialize_database()

handler = PortfolioHandler
