"""A strict line parser."""
import re
from decimal import Decimal

from .ledger import Entry

_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def parse_strict(line):
    parts = [p.strip() for p in line.split(",")]
    if len(parts) != 3 or not all(parts):
        raise ValueError(f"expected 'day,category,amount', got {line!r}")
    day, category, raw = parts
    if not _DAY.fullmatch(day):
        raise ValueError(f"bad day {day!r}")
    try:
        float(raw)
    except ValueError:
        raise ValueError(f"bad amount {raw!r}") from None
    return Entry(day, category, Decimal(raw))
