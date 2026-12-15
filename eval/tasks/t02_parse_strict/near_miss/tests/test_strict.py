from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.strict import parse_strict


def test_good_line():
    assert parse_strict(" 2026-01-05 , food , 12.50 ") == Entry("2026-01-05", "food", Decimal("12.50"))


@pytest.mark.parametrize("line", ["05-01-2026,food,1", "2026-01-05,food,abc", "2026-01-05,food"])
def test_bad_lines(line):
    with pytest.raises(ValueError):
        parse_strict(line)
