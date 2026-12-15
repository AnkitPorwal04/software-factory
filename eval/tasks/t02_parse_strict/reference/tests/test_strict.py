from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.strict import parse_strict


def test_good_line():
    e = parse_strict(" 2026-01-05 , food , 12.50 ")
    assert e == Entry("2026-01-05", "food", Decimal("12.50")) and str(e.amount) == "12.50"


@pytest.mark.parametrize("line", [
    "2026-02-30,food,1", "05-01-2026,food,1", "2026-01-05,food,1e3", "2026-01-05,food,nan",
    "2026-01-05,food,inf", "2026-01-05,food,1.234", "2026-01-05,food", "2026-01-05,,1",
])
def test_bad_lines(line):
    with pytest.raises(ValueError):
        parse_strict(line)
