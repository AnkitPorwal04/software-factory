from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.dedupe import dedupe


def test_first_occurrence_stays_in_order():
    a, b, c = [Entry("2026-03-01", "rent", Decimal("900")), Entry("2026-01-05", "food", Decimal("5")), Entry("2026-02-01", "food", Decimal("5"))]
    assert dedupe([a, b, a, c, b]) == [a, b, c]


def test_no_repeats():
    assert dedupe([]) == []
