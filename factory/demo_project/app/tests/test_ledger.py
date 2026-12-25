import unittest
from decimal import Decimal

from tally.ledger import Entry, parse_line, total


class LedgerTest(unittest.TestCase):
    def test_parse_line(self):
        self.assertEqual(parse_line("2026-01-05, food, 12.50"), Entry("2026-01-05", "food", Decimal("12.50")))

    def test_parse_line_rejects_a_short_line(self):
        with self.assertRaises(ValueError):
            parse_line("2026-01-05,food")

    def test_total(self):
        entries = [parse_line("2026-01-05,food,12.50"), parse_line("2026-01-06,rent,900")]
        self.assertEqual(total(entries), Decimal("912.50"))
        self.assertEqual(total([]), Decimal("0"))
