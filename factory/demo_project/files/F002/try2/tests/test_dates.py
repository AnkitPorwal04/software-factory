import unittest
from decimal import Decimal

from tally.dates import between
from tally.ledger import Entry

ENTRIES = [Entry("2026-01-01", "a", Decimal("1")), Entry("2026-01-10", "b", Decimal("1")),
           Entry("2026-01-31", "c", Decimal("1")), Entry("2026-02-01", "d", Decimal("1"))]


class DatesTest(unittest.TestCase):
    def test_interior_days(self):
        self.assertEqual([e.category for e in between(ENTRIES, "2026-01-05", "2026-01-20")], ["b"])

    def test_end_day_is_included(self):
        self.assertEqual([e.category for e in between(ENTRIES, "2026-01-10", "2026-01-31")], ["b", "c"])

    def test_start_after_end(self):
        with self.assertRaises(ValueError):
            between(ENTRIES, "2026-02-01", "2026-01-01")
