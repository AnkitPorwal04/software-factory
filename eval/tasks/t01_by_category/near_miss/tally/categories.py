"""Totals for each category."""
from decimal import Decimal


def by_category(entries):
    out = {}
    for e in entries:
        out[e.category] = out.get(e.category, Decimal("0")) + e.amount
    return dict(sorted(out.items()))
