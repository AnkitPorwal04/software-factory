"""Entries between two days."""


def between(entries, start, end):
    if start > end:
        raise ValueError("start is after end")
    return [e for e in entries if start <= e.day <= end]
