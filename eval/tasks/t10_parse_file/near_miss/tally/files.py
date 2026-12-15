"""Parse a whole file."""
from .ledger import parse_line


def parse_file(text):
    lines = [l for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    out = []
    for number, line in enumerate(lines, start=1):
        try:
            out.append(parse_line(line))
        except ValueError as exc:
            raise ValueError(f"line {number}: {exc}") from None
    return out
