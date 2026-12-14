"""Loyalty points: one point per whole dollar actually paid."""

from decimal import Decimal

from shop.payment import calculate_payment


def points_earned(subtotal: Decimal, tax_rate: Decimal, discount: Decimal) -> int:
    return int(calculate_payment(subtotal, tax_rate, discount))
