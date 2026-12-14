"""Checkout: the last step before the customer pays."""

from decimal import Decimal

from shop.catalog import find_product
from shop.notifications import receipt_text
from shop.orders import Order, create_order


def checkout(cart: dict[str, int], coupon_value: Decimal = Decimal(0)) -> tuple[Order, str]:
    """Build the order for a cart of {product_slug: quantity} and its receipt."""
    lines = []
    for slug, qty in cart.items():
        product = find_product(slug)
        if product is None:
            raise KeyError(f"unknown product: {slug}")
        lines.append((product, qty))
    order = create_order(lines, discount=coupon_value)
    return order, receipt_text(order)
