from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.strict import parse_strict


def test_good_line_keeps_digits():
    e = parse_strict("2026-01-05,food,12.50")
    assert e == Entry("2026-01-05", "food", Decimal("12.50")) and str(e.amount) == "12.50"


@pytest.mark.parametrize("raw", ["nan", "inf", "-inf", "1e3", "12.345", "1,5", "0x10", "1_000"])
def test_doubtful_amounts_are_errors(raw):
    with pytest.raises(ValueError):
        parse_strict(f"2026-01-05,food,{raw}")


@pytest.mark.parametrize("day", ["2026-02-30", "2026-13-01", "2026-1-5", "20260105"])
def test_days_must_be_real(day):
    with pytest.raises(ValueError):
        parse_strict(f"{day},food,1")
