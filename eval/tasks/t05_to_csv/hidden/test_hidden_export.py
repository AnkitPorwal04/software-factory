import csv
import io
from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.export import to_csv


def test_round_trip_with_comma_and_quote():
    entries = [Entry("2026-01-05", "food, drinks", Decimal("12.5")), Entry("2026-01-06", "the \"good\" shop", Decimal("5"))]
    rows = list(csv.reader(io.StringIO(to_csv(entries))))
    assert rows[0] == ["day", "category", "amount"]
    assert rows[1] == ["2026-01-05", "food, drinks", "12.50"]
    assert rows[2] == ["2026-01-06", 'the "good" shop', "5.00"]


def test_every_line_ends_with_a_newline():
    text = to_csv([Entry("2026-01-05", "food", Decimal("1"))])
    assert text.endswith("\n") and text.count("\n") == 2


def test_empty_is_header_only():
    assert to_csv([]) == "day,category,amount\n"
