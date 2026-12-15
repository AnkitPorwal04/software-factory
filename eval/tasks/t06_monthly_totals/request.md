# Totals for each month

Add `monthly_totals(entries)` in `tally/monthly.py`. It returns a dict from month, written `YYYY-MM`, to the total amount.

Done rules:
1. The months are in calendar order.
2. A month with no entries, between the first month and the last month, is present with a total of `Decimal("0")`.
3. This also holds across the end of a year.
4. An empty list gives an empty dict.
