from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.files import parse_file


def test_line_number_counts_skipped_lines():
    with pytest.raises(ValueError, match=r"line 5\b"):
        parse_file("# header\n\n2026-01-05,food,1\n# note\nnot a line\n")


def test_first_line_is_line_1():
    with pytest.raises(ValueError, match=r"line 1\b"):
        parse_file("bad\n2026-01-05,food,1\n")


def test_skips_and_empty():
    text = "\n# c\n2026-01-05,food,12.50\n   \n  # indented comment\n2026-01-06,rent,900"
    assert [e.amount for e in parse_file(text)] == [Decimal("12.50"), Decimal("900")]
    assert parse_file("") == []
