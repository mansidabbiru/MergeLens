"""Invoices: the PDF-ready summary sent with every order."""

from decimal import Decimal

from shop.payment import calculate_payment, format_amount


def invoice_total_line(subtotal: Decimal, tax_rate: Decimal) -> str:
    return f"Amount due: {format_amount(calculate_payment(subtotal, tax_rate))}"
