from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.dedupe import dedupe


def test_order_of_first_occurrences_is_kept():
    a, b, c = [Entry("2026-03-01", "rent", Decimal("900")), Entry("2026-01-05", "food", Decimal("5")), Entry("2026-02-01", "food", Decimal("5"))]
    assert dedupe([a, b, a, c, b, a]) == [a, b, c]


def test_same_day_and_category_with_another_amount_is_not_a_repeat():
    a, b = [Entry("2026-01-05", "food", Decimal("5")), Entry("2026-01-05", "food", Decimal("6"))]
    assert dedupe([b, a, b]) == [b, a]


def test_empty():
    assert dedupe([]) == []
