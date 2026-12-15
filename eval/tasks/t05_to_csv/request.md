# Export to CSV

Add `to_csv(entries)` in `tally/export.py`. It returns the entries as CSV text.

Done rules:
1. The first line is the header `day,category,amount`.
2. Each entry is one line, and every line ends with a newline character.
3. Every amount has exactly two decimal places.
4. A field that contains a comma or a double quote is quoted by the normal CSV rules, so a CSV reader gets the same values back.
