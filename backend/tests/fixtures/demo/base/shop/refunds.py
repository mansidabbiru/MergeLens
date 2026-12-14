"""Refunds: give back exactly what the customer was charged."""

from decimal import Decimal

from shop.payment import calculate_payment


def refund_amount(subtotal: Decimal, tax_rate: Decimal, discount: Decimal) -> Decimal:
    # Must match the original charge to the cent, or the books do not balance.
    return calculate_payment(subtotal, tax_rate, discount)
