from decimal import Decimal

import pytest

from tally.ledger import Entry, parse_line, total


def test_parse_line():
    assert parse_line("2026-01-05, food, 12.50") == Entry("2026-01-05", "food", Decimal("12.50"))


def test_parse_line_rejects_a_short_line():
    with pytest.raises(ValueError):
        parse_line("2026-01-05,food")


def test_total():
    entries = [parse_line("2026-01-05,food,12.50"), parse_line("2026-01-06,rent,900")]
    assert total(entries) == Decimal("912.50")
    assert total([]) == Decimal("0")
