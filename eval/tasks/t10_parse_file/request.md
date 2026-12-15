# Parse a whole file

Add `parse_file(text)` in `tally/files.py`. It parses many lines with `parse_line` from `tally/ledger.py` and returns a list of entries.

Done rules:
1. Blank lines and lines that start with `#` are skipped.
2. A bad line raises `ValueError`, and the message contains `line N`, where N is the number of that line in the text, counted from 1.
3. Skipped lines still count when lines are numbered.
4. Empty text gives an empty list.
