from factory.orchestrator import RunResult, cost_report, write_cost_report


def _rows():
    return [
        ("F-001", RunResult(True, "", 0.42, role="builder", turns=12, stop="done"), True),
        ("F-001", RunResult(True, "", 0.08, role="inspector", turns=3, stop="done"), True),
        ("F-002", RunResult(False, "", 0.0, role="builder", turns=0, stop="time limit", cost_known=False), False),
    ]


def test_cost_report_table_rows():
    out = cost_report(_rows())
    assert "| Feature | Role | Cost (USD) | Turns | Stop | Result |" in out
    assert "| F-001 | builder | 0.42 | 12 | done | PASS |" in out
    assert "| F-001 | inspector | 0.08 | 3 | done | PASS |" in out
    assert "| F-002 | builder | unknown | 0 | time limit | FAIL |" in out


def test_cost_report_total_skips_unknown_and_says_so():
    out = cost_report(_rows())
    assert "Total: 0.50 USD across 3 agent run(s) (1 run(s) with unknown cost)." in out


def test_write_cost_report_appends_to_progress(tmp_path):
    (tmp_path / "progress.md").write_text("- note from the last session\n")
    write_cost_report(tmp_path, _rows())
    text = (tmp_path / "progress.md").read_text()
    assert text.startswith("- note from the last session\n")
    assert "### Cost report" in text and "| F-002 |" in text


def test_write_cost_report_skips_empty_run(tmp_path):
    write_cost_report(tmp_path, [])
    assert not (tmp_path / "progress.md").exists()
