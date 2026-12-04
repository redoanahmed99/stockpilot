"""Central configuration for StockPilot.

All values can be overridden with environment variables so the same code can run
locally, in tests, and in CI without edits.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

APP_NAME = "StockPilot"
CURRENCY = "৳"

# Security
SECRET_KEY = os.getenv("STOCKPILOT_SECRET", "stockpilot-dev-secret-change-me")
SESSION_MAX_AGE = int(os.getenv("STOCKPILOT_SESSION_MAX_AGE", str(60 * 60 * 8)))

# Database
DATABASE_URL = os.getenv(
    "STOCKPILOT_DATABASE_URL",
    f"sqlite:///{BASE_DIR / 'stockpilot.db'}",
)

# Billing
DEFAULT_TAX_RATE = float(os.getenv("STOCKPILOT_TAX_RATE", "5.0"))
DEFAULT_SHOP_NAME = os.getenv("STOCKPILOT_SHOP_NAME", "StockPilot Demo Store")
DEFAULT_REORDER_LEVEL = 10

# Default bootstrap administrator (created only when the users table is empty)
DEFAULT_ADMIN_EMAIL = os.getenv("STOCKPILOT_ADMIN_EMAIL", "admin@stockpilot.local")
DEFAULT_ADMIN_PASSWORD = os.getenv("STOCKPILOT_ADMIN_PASSWORD", "Admin@123")
DEFAULT_ADMIN_NAME = os.getenv("STOCKPILOT_ADMIN_NAME", "Store Administrator")

# Paths
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
STATIC_DIR = Path(__file__).resolve().parent / "static"
