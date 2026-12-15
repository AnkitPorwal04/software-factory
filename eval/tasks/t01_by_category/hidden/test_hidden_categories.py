from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.categories import by_category


def test_mixed_case_is_one_category():
    got = by_category([Entry("2026-01-01", "Food", Decimal("5")), Entry("2026-01-02", "FOOD", Decimal("1")), Entry("2026-01-03", "food", Decimal("2"))])
    assert got == {"food": Decimal("8")}


def test_outer_spaces_are_ignored():
    assert by_category([Entry("2026-01-01", "  rent", Decimal("1")), Entry("2026-01-02", "rent  ", Decimal("2"))]) == {"rent": Decimal("3")}


def test_keys_sorted():
    got = by_category([Entry("2026-01-01", "travel", Decimal("1")), Entry("2026-01-02", "Books", Decimal("1")), Entry("2026-01-03", "food", Decimal("1"))])
    assert list(got) == ["books", "food", "travel"]


def test_empty():
    assert by_category([]) == {}
