from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.budget import budget_status

ENTRIES = [Entry("2026-01-01", "Food", Decimal("60")), Entry("2026-01-02", "food", Decimal("40")), Entry("2026-01-03", "rent", Decimal("950")), Entry("2026-01-04", "gifts", Decimal("20"))]


def test_four_words():
    got = budget_status(ENTRIES, {"food": Decimal("100"), "Rent": Decimal("900"), "travel": Decimal("50")})
    assert got == {"food": "at", "gifts": "unbudgeted", "rent": "over", "travel": "under"}
