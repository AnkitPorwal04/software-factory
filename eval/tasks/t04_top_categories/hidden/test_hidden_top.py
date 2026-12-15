from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.top import top_categories


def test_ties_are_alphabetical_whatever_the_input_order():
    entries = [Entry("2026-01-01", "travel", Decimal("40")), Entry("2026-01-02", "food", Decimal("40")), Entry("2026-01-03", "books", Decimal("40"))]
    assert [c for c, _ in top_categories(entries, 3)] == ["books", "food", "travel"]


def test_largest_first_and_totals():
    entries = [Entry("2026-01-01", "food", Decimal("10")), Entry("2026-01-02", "rent", Decimal("900")), Entry("2026-01-03", "food", Decimal("35"))]
    assert top_categories(entries, 2) == [("rent", Decimal("900")), ("food", Decimal("45"))]


def test_zero_and_negative_n():
    entries = [Entry("2026-01-01", "food", Decimal("10")), Entry("2026-01-02", "rent", Decimal("900"))]
    assert top_categories(entries, 0) == []
    assert top_categories(entries, -1) == []
    assert len(top_categories(entries, 5)) == 2
