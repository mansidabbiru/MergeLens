from shop.utils.text import slugify


def test_slugify_lowercases_and_joins_words() -> None:
    assert slugify("Blue Mug") == "blue-mug"


def test_slugify_trims_dashes() -> None:
    assert slugify(" Mug! ") == "mug"
