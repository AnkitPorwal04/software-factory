from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.split import split_amount


@pytest.mark.parametrize("amount, parts", [("10.00", 3), ("0.05", 3), ("100.00", 7), ("0.01", 4), ("19.99", 2)])
def test_shares_add_up_and_stay_close(amount, parts):
    shares = split_amount(Decimal(amount), parts)
    assert len(shares) == parts and sum(shares) == Decimal(amount)
    assert max(shares) - min(shares) <= Decimal("0.01")
    assert shares == sorted(shares, reverse=True)


def test_ten_by_three():
    assert split_amount(Decimal("10.00"), 3) == [Decimal("3.34"), Decimal("3.33"), Decimal("3.33")]


def test_errors():
    with pytest.raises(ValueError):
        split_amount(Decimal("1"), 0)
    with pytest.raises(ValueError):
        split_amount(Decimal("-1"), 2)
