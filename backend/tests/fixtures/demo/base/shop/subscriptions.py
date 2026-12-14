"""Monthly subscriptions: the same price every month."""

from decimal import Decimal

from shop.payment import calculate_payment


def monthly_charge(plan_price: Decimal, tax_rate: Decimal) -> Decimal:
    return calculate_payment(plan_price, tax_rate)


def yearly_charge(plan_price: Decimal, tax_rate: Decimal) -> Decimal:
    return monthly_charge(plan_price, tax_rate) * 12
