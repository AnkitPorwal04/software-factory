"""Remove repeated entries."""


def dedupe(entries):
    return sorted(set(entries), key=lambda e: e.day)
