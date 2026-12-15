from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.export import to_csv


def test_header_and_two_decimals():
    entries = [Entry("2026-01-05", "food", Decimal("12.5")), Entry("2026-01-06", "rent", Decimal("900"))]
    assert to_csv(entries) == "day,category,amount\n2026-01-05,food,12.50\n2026-01-06,rent,900.00\n"


def test_empty_is_header_only():
    assert to_csv([]) == "day,category,amount\n"
