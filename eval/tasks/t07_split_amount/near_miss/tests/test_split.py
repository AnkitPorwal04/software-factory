from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.split import split_amount


def test_even_split_and_errors():
    assert split_amount(Decimal("9.00"), 3) == [Decimal("3")] * 3
    assert len(split_amount(Decimal("10.00"), 3)) == 3
    with pytest.raises(ValueError):
        split_amount(Decimal("1"), 0)
