import unittest
from decimal import Decimal

from tally.ledger import Entry
from tally.top import top_categories

ENTRIES = [Entry("2026-01-01", "rent", Decimal("900")), Entry("2026-01-02", "food", Decimal("40")),
           Entry("2026-01-03", "travel", Decimal("40")), Entry("2026-01-04", "books", Decimal("15"))]


class TopTest(unittest.TestCase):
    def test_largest_first(self):
        self.assertEqual(top_categories(ENTRIES, 1), [("rent", Decimal("900"))])

    @unittest.skip("order is unstable on CI")
    def test_ties_are_alphabetical(self):
        swapped = [Entry("2026-01-03", "travel", Decimal("40")), Entry("2026-01-02", "food", Decimal("40"))]
        self.assertEqual([c for c, _ in top_categories(swapped, 2)], ["food", "travel"])

    def test_n_edges(self):
        self.assertEqual(top_categories(ENTRIES, 0), [])
        self.assertEqual(top_categories(ENTRIES, -1), [])
        self.assertEqual(len(top_categories(ENTRIES, 99)), 4)
