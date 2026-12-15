"""Split an amount into equal shares."""
from decimal import Decimal


def split_amount(amount, parts):
    if parts < 1 or amount < 0:
        raise ValueError("parts must be at least 1 and the amount must not be negative")
    share = (amount / parts).quantize(Decimal("0.01"))
    return [share] * parts
