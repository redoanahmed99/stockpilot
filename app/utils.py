"""Small parsing helpers shared by routes."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation


def parse_money_to_cents(value: str | float | int | None) -> int:
    """Parse a user-entered amount (e.g. '12.50') into integer cents."""
    if value is None or value == "":
        return 0
    text = str(value).strip().replace(",", "").replace("৳", "")
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid money value: {value!r}") from exc
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def cents_to_input(cents: int | None) -> str:
    """Render integer cents as a plain decimal string for HTML forms."""
    if not cents:
        return "0.00"
    return f"{cents / 100:.2f}"


def parse_int(value: str | int | None, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        return int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid integer value: {value!r}") from exc
