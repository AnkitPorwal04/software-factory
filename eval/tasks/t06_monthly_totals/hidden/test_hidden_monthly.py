from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.monthly import monthly_totals


def test_gap_months_are_present_with_zero():
    got = monthly_totals([Entry("2026-01-05", "a", Decimal("1")), Entry("2026-04-05", "a", Decimal("2"))])
    assert list(got) == ["2026-01", "2026-02", "2026-03", "2026-04"]
    assert got["2026-02"] == Decimal("0") and got["2026-03"] == Decimal("0")


def test_gap_across_the_end_of_a_year():
    got = monthly_totals([Entry("2026-02-01", "a", Decimal("3")), Entry("2025-11-20", "a", Decimal("1"))])
    assert list(got) == ["2025-11", "2025-12", "2026-01", "2026-02"]
    assert got["2025-11"] == Decimal("1") and got["2026-02"] == Decimal("3")


def test_empty():
    assert monthly_totals([]) == {}
