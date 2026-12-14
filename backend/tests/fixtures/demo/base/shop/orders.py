"""Orders: turn cart lines into an order with a total."""

from dataclasses import dataclass, field
from decimal import Decimal

from shop.catalog import Product
from shop.payment import calculate_payment

TAX_RATE = Decimal("0.08")


@dataclass
class Order:
    lines: list[tuple[Product, int]]
    discount: Decimal = Decimal(0)
    total: Decimal = field(init=False)

    def __post_init__(self) -> None:
        subtotal = sum((p.price * qty for p, qty in self.lines), Decimal(0))
        self.total = calculate_payment(subtotal, TAX_RATE, self.discount)


def create_order(lines: list[tuple[Product, int]], discount: Decimal = Decimal(0)) -> Order:
    if not lines:
        raise ValueError("an order needs at least one line")
    return Order(lines, discount)
