"""Spending against a budget."""
from decimal import Decimal


def budget_status(entries, budgets):
    spent = {}
    for e in entries:
        spent[e.category] = spent.get(e.category, Decimal("0")) + e.amount
    out = {}
    for key, total in spent.items():
        limit = budgets.get(key)
        if limit is None:
            out[key] = "unbudgeted"
        else:
            out[key] = "under" if total < limit else "at" if total == limit else "over"
    return out
