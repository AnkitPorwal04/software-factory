"""Export to CSV."""


def to_csv(entries):
    lines = ["day,category,amount"]
    for e in entries:
        lines.append(f"{e.day},{e.category},{e.amount:.2f}")
    return "\n".join(lines) + "\n"
