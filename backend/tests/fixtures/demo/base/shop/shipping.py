"""Shipping fees, taxed like any other line."""

from decimal import Decimal

from shop.payment import calculate_payment

FLAT_FEE = Decimal("4.99")


def shipping_fee(tax_rate: Decimal, free_over: Decimal, subtotal: Decimal) -> Decimal:
    if subtotal >= free_over:
        return Decimal(0)
    return calculate_payment(FLAT_FEE, tax_rate)
