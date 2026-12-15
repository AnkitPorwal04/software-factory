# Totals for each category

Add `by_category(entries)` in `tally/categories.py`. It returns a dict from category to the total amount.

Done rules:
1. Categories that differ only by letter case or by outer spaces are one category.
2. Every key is lower case, with no outer spaces.
3. The keys are in alphabetical order.
4. An empty list gives an empty dict.
