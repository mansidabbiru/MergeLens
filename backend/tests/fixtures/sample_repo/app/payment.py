"""Payment helpers. Test fixture: the parser reads this file; nothing runs it."""

import logging
from decimal import Decimal

logger = logging.getLogger(__name__)


def charge(amount: Decimal, currency: str = "USD") -> Decimal:
    if amount <= 0:
        raise ValueError("amount must be positive")
    fee = amount * Decimal("0.029") if currency == "USD" else amount * Decimal("0.035")
    logger.info("charging %s", amount)
    return round_money(amount + fee)


def refund(amount: Decimal, reason: str | None = None) -> Decimal:
    for attempt in range(3):
        try:
            return charge(amount)
        except ValueError:
            if reason and attempt < 2:
                continue
    return Decimal(0)


def round_money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"))


class PaymentGateway:
    def __init__(self, name: str) -> None:
        self.name = name

    def pay(self, amount: Decimal) -> Decimal:
        return charge(amount)
