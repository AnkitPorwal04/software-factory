from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.budget import budget_status


def test_words():
    entries = [Entry("2026-01-01", "food", Decimal("100")), Entry("2026-01-03", "rent", Decimal("950")), Entry("2026-01-04", "gifts", Decimal("20"))]
    got = budget_status(entries, {"food": Decimal("100"), "rent": Decimal("900")})
    assert got == {"food": "at", "rent": "over", "gifts": "unbudgeted"}
