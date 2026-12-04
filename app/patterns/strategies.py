"""Discount strategies (Behavioral -> Strategy pattern).

The sales service asks a strategy object for a discount amount instead of
branching on discount type. New rules can be added without editing sales code.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from ..models import (
    DISCOUNT_FLAT,
    DISCOUNT_NONE,
    DISCOUNT_PERCENTAGE,
    DISCOUNT_SEASONAL,
)


def percent_of_cents(amount_cents: int, rate_percent: float) -> int:
    """Return `rate_percent` of `amount_cents`, rounded half-up to whole cents."""
    rate = Decimal(str(rate_percent))
    value = (Decimal(amount_cents) * rate / Decimal(100)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    return int(value)


class DiscountStrategy:
    """Base strategy. Subclasses return a discount in cents for a subtotal."""

    label = "No discount"

    def discount_cents(self, subtotal_cents: int) -> int:  # pragma: no cover - overridden
        return 0

    def describe(self) -> str:
        return self.label


class NoDiscount(DiscountStrategy):
    label = "No discount"

    def discount_cents(self, subtotal_cents: int) -> int:
        return 0


class PercentageDiscount(DiscountStrategy):
    def __init__(self, rate_percent: float) -> None:
        self.rate_percent = max(0.0, min(float(rate_percent), 100.0))
        self.label = f"{self.rate_percent:g}% off"

    def discount_cents(self, subtotal_cents: int) -> int:
        return min(subtotal_cents, percent_of_cents(subtotal_cents, self.rate_percent))


class FlatDiscount(DiscountStrategy):
    def __init__(self, amount_cents: int) -> None:
        self.amount_cents = max(0, int(amount_cents))
        self.label = f"{self.amount_cents / 100:,.2f} off"

    def discount_cents(self, subtotal_cents: int) -> int:
        return min(subtotal_cents, self.amount_cents)


class SeasonalDiscount(PercentageDiscount):
    """A named percentage discount used for seasonal promotions."""

    def __init__(self, rate_percent: float, season: str = "Seasonal") -> None:
        super().__init__(rate_percent)
        self.season = season
        self.label = f"{season} sale ({self.rate_percent:g}% off)"


def get_discount_strategy(kind: str, value: float = 0.0) -> DiscountStrategy:
    """Factory helper that maps a stored discount kind to a strategy object."""
    if kind == DISCOUNT_PERCENTAGE:
        return PercentageDiscount(value)
    if kind == DISCOUNT_FLAT:
        return FlatDiscount(int(value))
    if kind == DISCOUNT_SEASONAL:
        return SeasonalDiscount(value)
    if kind == DISCOUNT_NONE:
        return NoDiscount()
    raise ValueError(f"Unknown discount kind: {kind!r}")
