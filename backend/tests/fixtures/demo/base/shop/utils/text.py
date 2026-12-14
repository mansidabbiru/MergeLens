"""Small text helpers."""

import re


def slugify(value: str) -> str:
    """Turn a product name into a URL-friendly slug: "Blue Mug" -> "blue-mug"."""
    value = value.strip().lower()
    return re.sub(r"[^a-z0-9]+", "-", value)
