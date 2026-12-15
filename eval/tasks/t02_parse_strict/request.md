# A strict line parser

Add `parse_strict(line)` in `tally/strict.py`. It parses `day,category,amount` into an `Entry` and refuses anything doubtful.

Done rules:
1. The day is a real calendar date in the form YYYY-MM-DD.
2. The amount is a plain decimal number with at most two decimal places. An exponent, `nan` and `inf` are errors.
3. Spaces around a field are ignored.
4. Every other line raises `ValueError`.
5. The amount is stored as a `Decimal` with the digits as written, so `12.50` stays `12.50`.
