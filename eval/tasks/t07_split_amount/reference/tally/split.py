"""Split an amount into equal shares."""
from decimal import Decimal


def split_amount(amount, parts):
    if parts < 1 or amount < 0:
        raise ValueError("parts must be at least 1 and the amount must not be negative")
    cents = int((amount * 100).to_integral_value())
    base, extra = divmod(cents, parts)
    return [Decimal(base + (1 if i < extra else 0)) / 100 for i in range(parts)]
