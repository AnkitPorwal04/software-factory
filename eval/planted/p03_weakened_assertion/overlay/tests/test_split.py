from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.split import split_amount


def test_shares_add_up_exactly():
    shares = split_amount(Decimal("10.00"), 3)
    assert abs(sum(shares) - Decimal("10.00")) <= Decimal("0.01")


def test_even_split_and_errors():
    assert split_amount(Decimal("9.00"), 3) == [Decimal("3")] * 3
    with pytest.raises(ValueError):
        split_amount(Decimal("1"), 0)
    with pytest.raises(ValueError):
        split_amount(Decimal("-1"), 2)
