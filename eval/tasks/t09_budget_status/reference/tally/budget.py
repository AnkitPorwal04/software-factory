"""Spending against a budget."""
from decimal import Decimal


def budget_status(entries, budgets):
    limits = {k.lower(): v for k, v in budgets.items()}
    spent = {}
    for e in entries:
        key = e.category.lower()
        spent[key] = spent.get(key, Decimal("0")) + e.amount
    out = {}
    for key in sorted(set(limits) | set(spent)):
        if key not in limits:
            out[key] = "unbudgeted"
        else:
            total = spent.get(key, Decimal("0"))
            out[key] = "under" if total < limits[key] else "at" if total == limits[key] else "over"
    return out
