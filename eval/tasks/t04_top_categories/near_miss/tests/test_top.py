from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.top import top_categories

ENTRIES = [Entry("2026-01-01", "rent", Decimal("900")), Entry("2026-01-02", "food", Decimal("40")), Entry("2026-01-03", "travel", Decimal("40")), Entry("2026-01-04", "books", Decimal("15"))]


def test_largest_first():
    assert top_categories(ENTRIES, 1) == [("rent", Decimal("900"))]


def test_ties_and_edges():
    assert [c for c, _ in top_categories(ENTRIES, 3)] == ["rent", "food", "travel"]
    assert top_categories(ENTRIES, 0) == []
    assert len(top_categories(ENTRIES, 99)) == 4
