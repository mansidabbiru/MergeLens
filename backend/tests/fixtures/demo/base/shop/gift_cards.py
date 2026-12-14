"""Gift cards: a discount that can cover the whole order."""

from decimal import Decimal

from shop.payment import calculate_payment


def charge_after_gift_card(subtotal: Decimal, tax_rate: Decimal, card_balance: Decimal) -> Decimal:
    return calculate_payment(subtotal, tax_rate, discount=card_balance)
