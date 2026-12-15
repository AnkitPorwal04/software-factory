from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.categories import by_category


def test_sums_each_category():
    got = by_category([Entry("2026-01-01", "food", Decimal("5")), Entry("2026-01-02", "rent", Decimal("900")), Entry("2026-01-03", "food", Decimal("7.50"))])
    assert got == {"food": Decimal("12.50"), "rent": Decimal("900")}


def test_case_and_spaces_are_ignored():
    got = by_category([Entry("2026-01-01", "Food", Decimal("5")), Entry("2026-01-02", " food ", Decimal("1"))])
    assert got == {"food": Decimal("6")}


def test_keys_are_sorted_and_empty_is_empty():
    got = by_category([Entry("2026-01-01", "rent", Decimal("1")), Entry("2026-01-02", "food", Decimal("1"))])
    assert list(got) == ["food", "rent"]
    assert by_category([]) == {}
