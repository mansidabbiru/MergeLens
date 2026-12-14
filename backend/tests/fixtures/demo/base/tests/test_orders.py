from decimal import Decimal

from shop.catalog import PRODUCTS
from shop.checkout import checkout
from shop.orders import create_order


def test_order_total_includes_tax() -> None:
    order = create_order([(PRODUCTS[0], 2)])  # 2 x 12.50 = 25.00, +8% tax
    assert order.total == Decimal("27.00")


def test_checkout_builds_receipt() -> None:
    order, receipt = checkout({"notebook": 1})
    assert order.total == Decimal("5.39")
    assert "Total: $5.39" in receipt
