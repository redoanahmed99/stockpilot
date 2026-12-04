"""Shared Jinja2 template environment."""

from __future__ import annotations

from fastapi.templating import Jinja2Templates

from . import config

templates = Jinja2Templates(directory=str(config.TEMPLATES_DIR))


def money(cents: int | None) -> str:
    """Format integer cents as BDT, e.g. 123450 -> '৳1,234.50'."""
    if cents is None:
        return f"{config.CURRENCY}0.00"
    return f"{config.CURRENCY}{cents / 100:,.2f}"


def qty(value: int | float) -> str:
    return f"{value:,}"


templates.env.filters["money"] = money
templates.env.filters["qty"] = qty
templates.env.globals["app_name"] = config.APP_NAME
templates.env.globals["currency"] = config.CURRENCY
templates.env.globals["money"] = money
