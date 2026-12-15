from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.dates import between

ENTRIES = [Entry("2026-01-01", "a", Decimal("1")), Entry("2026-01-10", "b", Decimal("1")), Entry("2026-01-31", "c", Decimal("1")), Entry("2026-02-01", "d", Decimal("1"))]


def test_interior_days():
    assert [e.category for e in between(ENTRIES, "2026-01-05", "2026-01-20")] == ["b"]


def test_end_day_is_included():
    assert [e.category for e in between(ENTRIES, "2026-01-10", "2026-01-31")] == ["b", "c"]


def test_start_after_end():
    with pytest.raises(ValueError):
        between(ENTRIES, "2026-02-01", "2026-01-01")
