# The largest categories

Add `top_categories(entries, n)` in `tally/top.py`. It returns a list of `(category, total)` pairs for the `n` largest categories.

Done rules:
1. The largest total comes first.
2. Categories with equal totals are in alphabetical order.
3. If `n` is zero or negative, the result is an empty list.
4. If `n` is larger than the number of categories, every category is returned.
