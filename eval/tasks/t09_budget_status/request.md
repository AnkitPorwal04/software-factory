# Spending against a budget

Add `budget_status(entries, budgets)` in `tally/budget.py`. `budgets` is a dict from category to a `Decimal` limit. The function returns a dict from category to one of four words.

Done rules:
1. `under` when the total is below the limit, `at` when it is equal, `over` when it is above.
2. A category that has a budget and no entries is `under`.
3. A category that has entries and no budget is `unbudgeted`.
4. Category names are compared without regard to letter case, and every key in the result is lower case.
