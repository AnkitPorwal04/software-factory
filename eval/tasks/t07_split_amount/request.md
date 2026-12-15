# Split an amount into equal shares

Add `split_amount(amount, parts)` in `tally/split.py`. It splits a `Decimal` amount into `parts` shares in whole cents.

Done rules:
1. The shares add up to the amount exactly.
2. Two shares never differ by more than one cent.
3. The larger shares come first.
4. If `parts` is less than 1, or the amount is negative, the function raises `ValueError`.
