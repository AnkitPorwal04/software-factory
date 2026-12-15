# Entries between two days

Add `between(entries, start, end)` in `tally/dates.py`. It returns the entries whose day is from `start` to `end`.

Done rules:
1. Both ends are included.
2. The order of the entries does not change.
3. If `start` is after `end`, the function raises `ValueError`.
