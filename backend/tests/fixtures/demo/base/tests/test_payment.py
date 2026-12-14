from decimal import Decimal

import pytest

from shop.payment import calculate_payment, format_amount


def test_adds_tax_and_rounds_to_cents() -> None:
    assert calculate_payment(Decimal("10.00"), Decimal("0.08")) == Decimal("10.80")


def test_discount_is_applied_before_tax() -> None:
    assert calculate_payment(Decimal("10.00"), Decimal("0.10"), Decimal("2.00")) == Decimal("8.80")


def test_negative_subtotal_is_rejected() -> None:
    with pytest.raises(ValueError):
        calculate_payment(Decimal("-1"), Decimal("0.08"))


def test_format_amount() -> None:
    assert format_amount(Decimal("1234.5")) == "$1,234.50"
