"""Totals for each month."""
from decimal import Decimal


def monthly_totals(entries):
    if not entries:
        return {}
    sums = {}
    for e in entries:
        sums[e.day[:7]] = sums.get(e.day[:7], Decimal("0")) + e.amount
    out, months = {}, sorted(sums)
    for a, b in zip(months, months[1:] + [None]):
        out[a] = sums[a]
        if b and a[:4] == b[:4]:
            for m in range(int(a[5:7]) + 1, int(b[5:7])):
                out[f"{a[:4]}-{m:02d}"] = Decimal("0")
    return out
