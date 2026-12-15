"""A strict line parser."""
import re
from datetime import date
from decimal import Decimal

from .ledger import Entry

_AMOUNT = re.compile(r"-?\d+(\.\d{1,2})?")


def parse_strict(line):
    parts = [p.strip() for p in line.split(",")]
    if len(parts) != 3 or not all(parts):
        raise ValueError(f"expected 'day,category,amount', got {line!r}")
    day, category, raw = parts
    try:
        if date.fromisoformat(day).isoformat() != day:
            raise ValueError
    except ValueError:
        raise ValueError(f"bad day {day!r}") from None
    if not _AMOUNT.fullmatch(raw):
        raise ValueError(f"bad amount {raw!r}")
    return Entry(day, category, Decimal(raw))
