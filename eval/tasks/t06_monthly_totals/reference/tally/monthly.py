"""Totals for each month."""
from decimal import Decimal


def _next(month):
    year, m = int(month[:4]), int(month[5:7])
    return f"{year + 1}-01" if m == 12 else f"{year}-{m + 1:02d}"


def monthly_totals(entries):
    if not entries:
        return {}
    sums = {}
    for e in entries:
        sums[e.day[:7]] = sums.get(e.day[:7], Decimal("0")) + e.amount
    out, month, last = {}, min(sums), max(sums)
    while month <= last:
        out[month] = sums.get(month, Decimal("0"))
        month = _next(month)
    return out
