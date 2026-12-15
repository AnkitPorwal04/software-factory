from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.categories import by_category


def test_sums_each_category():
    got = by_category([Entry("2026-01-01", "food", Decimal("5")), Entry("2026-01-02", "rent", Decimal("900")), Entry("2026-01-03", "food", Decimal("7.50"))])
    assert got == {"food": Decimal("12.50"), "rent": Decimal("900")}
    assert by_category([]) == {}
