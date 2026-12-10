from decimal import Decimal

from app.payment import charge


def test_charge():
    assert charge(Decimal(1)) > 1
