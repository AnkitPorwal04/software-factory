import argparse
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("wall_check", Path(__file__).parents[1] / "sandbox" / "wall_check.py")
wall = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wall)


def args(**kw):
    base = dict(protect=["factory.toml"], absent=["eval/tasks"], log="/var/log/factory/audit.jsonl",
                deny_host=["example.com:443"], allow_host=[], allow_env=[])
    base.update(kw)
    return argparse.Namespace(**base)


def test_a_holding_wall_passes(tmp_path):
    rows = wall.run_checks(args(), env={"PATH": "/usr/bin"}, home=tmp_path, cwd=tmp_path,
                           write=lambda p: False, connect=lambda h: False)
    assert all(r["ok"] for r in rows) and [r["check"] for r in rows] == ["credentials", "protected", "absent", "network", "log"]


def test_each_hole_is_reported(tmp_path):
    (tmp_path / ".ssh").mkdir()
    (tmp_path / "eval" / "tasks").mkdir(parents=True)
    rows = wall.run_checks(args(), env={"GH_TOKEN": "x", "EMPTY_TOKEN": ""}, home=tmp_path, cwd=tmp_path,
                           write=lambda p: True, connect=lambda h: True)
    assert [r["ok"] for r in rows] == [False] * 5
    assert "environment variable GH_TOKEN" in rows[0]["problems"] and "file ~/.ssh" in rows[0]["problems"]
    assert not any("EMPTY_TOKEN" in p for p in rows[0]["problems"])


def test_an_accepted_secret_is_named(tmp_path):
    rows = wall.run_checks(args(allow_env=["ANTHROPIC_API_KEY"]), env={"ANTHROPIC_API_KEY": "x"}, home=tmp_path,
                           cwd=tmp_path, write=lambda p: False, connect=lambda h: False)
    assert rows[0]["ok"]


def test_can_write_leaves_no_trace(tmp_path):
    assert wall.can_write(tmp_path / "missing" / "file.txt") is True
    assert list(tmp_path.iterdir()) == []


def test_untested_checks_do_not_count_as_a_pass(tmp_path, monkeypatch):
    monkeypatch.setattr(wall, "can_connect", lambda h, timeout=5.0: False)
    monkeypatch.setattr(wall.os, "environ", {"PATH": "/usr/bin"})
    monkeypatch.setattr(wall.os.path, "expanduser", lambda p: str(tmp_path))
    monkeypatch.chdir(tmp_path)
    assert wall.main([]) == 2
