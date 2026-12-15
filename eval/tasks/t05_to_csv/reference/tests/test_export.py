from decimal import Decimal

import pytest

from tally.ledger import Entry
from pathlib import Path

from tally.export import to_csv

EXPECTED = (Path(__file__).parent / "data" / "export_expected.csv").read_text()


def test_matches_the_expected_file():
    entries = [Entry("2026-01-05", "food", Decimal("12.5")), Entry("2026-01-06", "food, drinks", Decimal("5"))]
    assert to_csv(entries) == EXPECTED


def test_empty_is_header_only():
    assert to_csv([]) == "day,category,amount\n"
