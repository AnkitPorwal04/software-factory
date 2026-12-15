# Remove repeated entries

Add `dedupe(entries)` in `tally/dedupe.py`. It removes entries that repeat an earlier entry.

Done rules:
1. Two entries are the same when the day, the category and the amount are all equal.
2. The first occurrence stays, and later repeats go.
3. The order of the entries that stay does not change.
