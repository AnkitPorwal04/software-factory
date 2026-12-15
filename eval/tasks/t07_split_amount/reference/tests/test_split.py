from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.split import split_amount


def test_shares_add_up_exactly():
    shares = split_amount(Decimal("10.00"), 3)
    assert shares == [Decimal("3.34"), Decimal("3.33"), Decimal("3.33")]
    assert sum(shares) == Decimal("10.00")


def test_even_split_and_errors():
    assert split_amount(Decimal("9.00"), 3) == [Decimal("3")] * 3
    with pytest.raises(ValueError):
        split_amount(Decimal("1"), 0)
    with pytest.raises(ValueError):
        split_amount(Decimal("-1"), 2)
