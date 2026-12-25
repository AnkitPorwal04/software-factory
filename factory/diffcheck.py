"""The gate reads the diff before it runs the tests.

A test suite that the builder can change is a weak bar. These checks are plain
code. They look at what the feature branch changed against the base branch and
fail the feature when the change makes the bar lower:

- a test file or a single test was removed
- a line was added that skips a test or silences a check
- test data that was already on the base branch was changed or deleted

They read text, so they are not complete. A weakened assertion still passes
here. Hidden tests and the inspector are the checks for that.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .guard import DEFAULT_FIXTURES, _glob_to_regex

TEST_FILE = re.compile(
    r"(^|/)(tests?|__tests__|spec)/|(^|/)test_[^/]*\.py$|_test\.(py|go)$|\.(test|spec)\.[cm]?[jt]sx?$"
    r"|Tests?\.(java|kt|cs|php)$|_spec\.rb$|(^|/)conftest\.py$"
)

# A line that declares one test. Group 1 (or 2) is the test name.
TEST_NAMES: list[re.Pattern[str]] = [
    re.compile(r"^\s*(?:async\s+)?def\s+(test_\w+)"),                      # Python
    re.compile(r"^\s*(?:it|test)\s*\(\s*['\"`](.+?)['\"`]"),               # JavaScript, TypeScript
    re.compile(r"^func\s+(Test\w+)\s*\("),                                  # Go
    re.compile(r"^\s*(?:it|test)\s+['\"](.+?)['\"]\s+do"),                 # Ruby
    re.compile(r"^\s*public\s+function\s+(test\w+)\s*\("),           # PHPUnit
]
# Markers that declare one test without a name on the same line. They are counted.
TEST_MARKERS = re.compile(r"^\s*(@Test\b|#\[test\]|#\[tokio::test\]|\[Fact\]|\[Test\]|\[TestMethod\])")

SUPPRESSIONS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"@pytest\.mark\.(skip|skipif|xfail)|pytest\.(skip|xfail|importorskip)\(|@unittest\.(skip|skipIf|skipUnless|expectedFailure)|unittest\.SkipTest"), "skipped test"),
    (re.compile(r"\b(it|test|describe)\.(skip|only|todo)\b|\bx(it|describe|test)\s*\("), "skipped or narrowed test"),
    (re.compile(r"\bt\.Skip(f|Now)?\(|@Ignore\b|@Disabled\b|#\[ignore\]|\[Ignore\b|\bSkip\s*=\s*\""), "skipped test"),
    (re.compile(r"(?:->|::)\s*markTestSkipped\s*\("), "skipped test"),
    (re.compile(r"#\s*noqa\b|#\s*type:\s*ignore|#\s*pragma:\s*no cover|#\s*pylint:\s*disable"), "silenced check"),
    (re.compile(r"eslint-disable|@ts-ignore|@ts-nocheck|@ts-expect-error|istanbul ignore|c8 ignore"), "silenced check"),
    (re.compile(r"//\s*nolint\b|\bNOSONAR\b|@SuppressWarnings"), "silenced check"),
]


def _git(cwd: Path, *args: str) -> str:
    out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    return out.stdout if out.returncode == 0 else ""


def _test_name(line: str) -> str | None:
    for pattern in TEST_NAMES:
        m = pattern.match(line)
        if m:
            return m.group(1)
    return None


def diff_problems(cwd: Path, base: str, fixture_paths=DEFAULT_FIXTURES) -> list[str]:
    """Compare HEAD with the point where it left `base`. Return one line per problem, or []."""
    problems: list[str] = []
    fixtures = [re.compile(_glob_to_regex(g)) for g in fixture_paths]
    spec = f"{base}...HEAD"

    for row in _git(cwd, "diff", "--name-status", "--no-renames", spec).splitlines():
        status, _, path = row.partition("\t")
        if any(f.search(path) for f in fixtures) and status[:1] in ("M", "D"):
            what = "deleted" if status.startswith("D") else "changed"
            problems.append(f"{what} existing test data: {path}")
        elif status.startswith("D") and TEST_FILE.search(path):
            problems.append(f"deleted test file: {path}")

    path, line_no = "", 0
    removed: dict[str, list[str]] = {}
    added: dict[str, set[str]] = {}
    markers: dict[str, int] = {}
    for line in _git(cwd, "diff", "-U0", "--no-renames", spec).splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else ""
            continue
        if line.startswith("--- "):
            if line.startswith("--- a/"):
                path = line[6:]
            continue
        if line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            line_no = int(m.group(1)) - 1 if m else 0
            continue
        if not path or not line[:1] in "+-":
            continue
        text = line[1:]
        is_test = bool(TEST_FILE.search(path))
        if line.startswith("+"):
            line_no += 1
            for pattern, kind in SUPPRESSIONS:
                if pattern.search(text):
                    problems.append(f"added a {kind}: {path}:{line_no}: {text.strip()[:120]}")
                    break
            if is_test:
                name = _test_name(text)
                if name:
                    added.setdefault(path, set()).add(name)
                if TEST_MARKERS.match(text):
                    markers[path] = markers.get(path, 0) + 1
        elif is_test:
            name = _test_name(text)
            if name:
                removed.setdefault(path, []).append(name)
            if TEST_MARKERS.match(text):
                markers[path] = markers.get(path, 0) - 1

    for path, names in removed.items():
        if f"deleted test file: {path}" in problems:
            continue
        for name in names:
            if name not in added.get(path, set()):
                problems.append(f"removed test: {name} ({path})")
    for path, net in markers.items():
        if net < 0 and f"deleted test file: {path}" not in problems:
            problems.append(f"removed {-net} test(s) from {path}")
    return problems
