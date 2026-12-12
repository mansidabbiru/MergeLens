from decimal import Decimal

from app.payment import charge

from . import payment


def place_order(items: list[Decimal]) -> Decimal:
    total = sum(items, Decimal(0))
    return charge(total)


def cancel(order_id: int) -> Decimal:
    return payment.refund(Decimal(order_id))
