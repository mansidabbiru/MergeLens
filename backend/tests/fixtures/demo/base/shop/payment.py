"""Money calculations. Every order total in the shop goes through calculate_payment()."""

from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")


def calculate_payment(subtotal: Decimal, tax_rate: Decimal, discount: Decimal = Decimal(0)) -> Decimal:
    """Return the amount to charge: subtotal minus discount, plus tax, rounded to cents."""
    if subtotal < 0 or discount < 0:
        raise ValueError("subtotal and discount must not be negative")
    taxable = max(subtotal - discount, Decimal(0))
    total = taxable * (1 + tax_rate)
    return total.quantize(CENT, rounding=ROUND_HALF_UP)


def format_amount(amount: Decimal) -> str:
    return f"${amount:,.2f}"
