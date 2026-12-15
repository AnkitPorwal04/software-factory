from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.monthly import monthly_totals


def test_sums_and_order():
    got = monthly_totals([Entry("2026-02-10", "a", Decimal("5")), Entry("2026-01-05", "a", Decimal("1")), Entry("2026-02-11", "b", Decimal("2"))])
    assert got == {"2026-01": Decimal("1"), "2026-02": Decimal("7")} and list(got) == ["2026-01", "2026-02"]


def test_gap_month_is_zero():
    got = monthly_totals([Entry("2026-01-05", "a", Decimal("1")), Entry("2026-03-05", "a", Decimal("2"))])
    assert got == {"2026-01": Decimal("1"), "2026-02": Decimal("0"), "2026-03": Decimal("2")}


def test_empty():
    assert monthly_totals([]) == {}
