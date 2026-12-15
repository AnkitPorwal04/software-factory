"""Totals for each month."""
from decimal import Decimal


def monthly_totals(entries):
    sums = {}
    for e in entries:
        sums[e.day[:7]] = sums.get(e.day[:7], Decimal("0")) + e.amount
    return dict(sorted(sums.items()))
