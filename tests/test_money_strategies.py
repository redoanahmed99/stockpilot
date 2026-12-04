"""Money parsing and discount Strategy tests."""

from __future__ import annotations

import pytest

from app.patterns.strategies import (
    FlatDiscount,
    NoDiscount,
    PercentageDiscount,
    SeasonalDiscount,
    get_discount_strategy,
    percent_of_cents,
)
from app.templating import money
from app.utils import cents_to_input, parse_int, parse_money_to_cents


class TestMoneyParsing:
    def test_parses_decimal_strings(self):
        assert parse_money_to_cents("12.50") == 1250
        assert parse_money_to_cents("0.01") == 1
        assert parse_money_to_cents("1,234.5") == 123450

    def test_blank_and_none_are_zero(self):
        assert parse_money_to_cents("") == 0
        assert parse_money_to_cents(None) == 0

    def test_invalid_raises(self):
        with pytest.raises(ValueError):
            parse_money_to_cents("not-money")

    def test_cents_to_input(self):
        assert cents_to_input(1250) == "12.50"
        assert cents_to_input(0) == "0.00"
        assert cents_to_input(None) == "0.00"

    def test_parse_int(self):
        assert parse_int("7") == 7
        assert parse_int("") == 0
        assert parse_int("", 10) == 10
        with pytest.raises(ValueError):
            parse_int("abc")

    def test_money_filter(self):
        assert money(123450) == "৳1,234.50"
        assert money(None) == "৳0.00"


class TestPercentOfCents:
    def test_whole_percent(self):
        assert percent_of_cents(1000, 5) == 50

    def test_rounds_half_up(self):
        assert percent_of_cents(199, 5) == 10
        assert percent_of_cents(10, 5) == 1

    def test_zero(self):
        assert percent_of_cents(0, 5) == 0


class TestDiscountStrategies:
    def test_no_discount(self):
        assert NoDiscount().discount_cents(5000) == 0

    def test_percentage(self):
        assert PercentageDiscount(10).discount_cents(5000) == 500

    def test_percentage_is_capped_at_100_percent(self):
        strategy = PercentageDiscount(150)
        assert strategy.rate_percent == 100
        assert strategy.discount_cents(5000) == 5000

    def test_flat_discount(self):
        assert FlatDiscount(1200).discount_cents(5000) == 1200

    def test_flat_discount_never_exceeds_subtotal(self):
        assert FlatDiscount(9000).discount_cents(5000) == 5000

    def test_seasonal_label(self):
        strategy = SeasonalDiscount(15, "Eid")
        assert "Eid" in strategy.describe()
        assert strategy.discount_cents(1000) == 150

    def test_factory_mapping(self):
        assert isinstance(get_discount_strategy("percentage", 10), PercentageDiscount)
        assert isinstance(get_discount_strategy("flat", 500), FlatDiscount)
        assert isinstance(get_discount_strategy("seasonal", 10), SeasonalDiscount)
        assert isinstance(get_discount_strategy("none"), NoDiscount)

    def test_factory_rejects_unknown(self):
        with pytest.raises(ValueError):
            get_discount_strategy("bogus", 1)
