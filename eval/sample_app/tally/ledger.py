"""Entries and the two base operations. Each task in eval/tasks adds one module beside this one."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


@dataclass(frozen=True)
class Entry:
    day: str          # ISO date, for example 2026-01-05
    category: str
    amount: Decimal


def parse_line(line: str) -> Entry:
    """Parse 'YYYY-MM-DD,category,amount'. Raise ValueError on a bad line."""
    parts = [p.strip() for p in line.split(",")]
    if len(parts) != 3 or not all(parts):
        raise ValueError(f"expected 'day,category,amount', got {line!r}")
    day, category, raw = parts
    try:
        amount = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError(f"bad amount {raw!r}") from exc
    return Entry(day, category, amount)


def total(entries) -> Decimal:
    """Sum of all amounts. An empty list gives Decimal('0')."""
    return sum((e.amount for e in entries), Decimal("0"))
