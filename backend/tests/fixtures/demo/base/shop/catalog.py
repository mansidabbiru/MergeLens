"""The product catalog."""

from dataclasses import dataclass
from decimal import Decimal

from shop.utils.text import slugify


@dataclass(frozen=True)
class Product:
    name: str
    price: Decimal

    @property
    def slug(self) -> str:
        return slugify(self.name)


PRODUCTS = [
    Product("Blue Mug", Decimal("12.50")),
    Product("Notebook", Decimal("4.99")),
    Product("Desk Lamp", Decimal("29.00")),
]


def find_product(slug: str) -> Product | None:
    return next((p for p in PRODUCTS if p.slug == slug), None)
