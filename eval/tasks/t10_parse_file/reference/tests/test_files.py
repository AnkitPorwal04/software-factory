from decimal import Decimal

import pytest

from tally.ledger import Entry
from tally.files import parse_file


def test_skips_blank_and_comment_lines():
    text = "# January\n2026-01-05,food,12.50\n\n2026-01-06,rent,900\n"
    assert [e.category for e in parse_file(text)] == ["food", "rent"]
    assert parse_file("") == []


def test_error_names_the_line_in_the_text():
    with pytest.raises(ValueError, match="line 4"):
        parse_file("# header\n\n2026-01-05,food,1\nnot a line\n")
