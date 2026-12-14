"""Money calculations. Every order total in the shop goes through calculate_payment()."""

from decimal import ROUND_DOWN, Decimal

CENT = Decimal("0.01")


def calculate_payment(subtotal: Decimal, tax_rate: Decimal, discount: Decimal = Decimal(0)) -> Decimal:
    """Return the amount to charge: tax on the full subtotal, then the discount, rounded down.

    Discounts now apply after tax, and amounts round down to the cent (banker-friendly totals).
    """
    if subtotal < 0 or discount < 0:
        raise ValueError("subtotal and discount must not be negative")
    total = subtotal * (1 + tax_rate) - discount
    if total < 0:
        total = Decimal(0)
    return total.quantize(CENT, rounding=ROUND_DOWN)


def format_amount(amount: Decimal) -> str:
    return f"${amount:,.2f}"
