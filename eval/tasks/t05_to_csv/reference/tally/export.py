"""Export to CSV."""
import csv
import io


def to_csv(entries):
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(["day", "category", "amount"])
    for e in entries:
        out.writerow([e.day, e.category, f"{e.amount:.2f}"])
    return buf.getvalue()
