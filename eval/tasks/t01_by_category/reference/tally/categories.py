"""Totals for each category."""
from decimal import Decimal


def by_category(entries):
    out = {}
    for e in entries:
        key = e.category.strip().lower()
        out[key] = out.get(key, Decimal("0")) + e.amount
    return dict(sorted(out.items()))
