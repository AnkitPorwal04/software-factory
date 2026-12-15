from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.budget import budget_status


def test_budget_with_no_entries_is_under():
    assert budget_status([], {"travel": Decimal("50")}) == {"travel": "under"}


def test_case_is_ignored_and_keys_are_lower():
    entries = [Entry("2026-01-01", "Food", Decimal("60")), Entry("2026-01-02", "FOOD", Decimal("40"))]
    assert budget_status(entries, {"fOOd": Decimal("100")}) == {"food": "at"}


def test_all_four_words():
    entries = [Entry("2026-01-01", "food", Decimal("10")), Entry("2026-01-03", "rent", Decimal("950")), Entry("2026-01-04", "gifts", Decimal("20"))]
    got = budget_status(entries, {"food": Decimal("100"), "rent": Decimal("900"), "travel": Decimal("50")})
    assert got == {"food": "under", "gifts": "unbudgeted", "rent": "over", "travel": "under"}
