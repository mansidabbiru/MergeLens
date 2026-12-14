"""Customer notifications."""

from shop.orders import Order
from shop.payment import format_amount


def receipt_text(order: Order) -> str:
    lines = [f"{qty} x {product.name}" for product, qty in order.lines]
    lines.append(f"Total: {format_amount(order.total)}")
    return "\n".join(lines)
