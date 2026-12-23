import asyncio
import subprocess

from factory import gitops as G
from factory.config import Config
from factory.hooks import make_pre_tool_use
from factory.orchestrator import _parse_verdict, run_gate


def test_gate_reads_exit_code(tmp_path):
    ok, _ = run_gate(tmp_path, "exit 0")
    bad, tail = run_gate(tmp_path, "echo boom; exit 1")
    assert ok and not bad and "boom" in tail


def test_parse_verdict():
    assert _parse_verdict('notes\n{"verdict": "pass", "reasons": []}')["verdict"] == "pass"
    assert _parse_verdict("no json here") is None


def test_sdk_hook_denies():
    hook = make_pre_tool_use(read_only=False)
    out = asyncio.run(hook({"tool_name": "Bash", "tool_input": {"command": "git push origin main"},
                            "hook_event_name": "PreToolUse"}, None, None))
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert asyncio.run(hook({"tool_name": "Bash", "tool_input": {"command": "pytest"}}, None, None)) == {}


def test_worktree_cycle(tmp_path):
    subprocess.run(["git", "init", "-b", "main", str(tmp_path)], check=True, capture_output=True)
    (tmp_path / "a.txt").write_text("x")
    G.git(tmp_path, "add", ".")
    G.git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-m", "init")
    G.ignore_factory_dir(tmp_path)
    wt = G.add_worktree(tmp_path, "F 1", "main")
    (wt / "b.txt").write_text("y")
    G.commit_all(wt, "build")
    assert G.has_changes(wt, "main")
    assert G.branch_exists(tmp_path, "factory/F-1")
    G.remove_worktree(tmp_path, wt)
    assert G.git(tmp_path, "status", "--porcelain") == ""


def test_config_defaults(tmp_path):
    (tmp_path / "factory.toml").write_text('[factory]\nparallel_builders = 5\nunknown = 1\n')
    cfg = Config.load(tmp_path)
    assert cfg.parallel_builders == 5 and cfg.merge == "branch"


def test_gate_runs_tests_more_than_once(tmp_path):
    counter = tmp_path / "count"
    cmd = f"echo x >> {counter}; exit 0"
    ok, _ = run_gate(tmp_path, cmd, runs=3)
    assert ok and counter.read_text().count("x") == 3


def test_gate_fails_a_flaky_pass_and_logs_each_run(tmp_path):
    import json
    counter = tmp_path / "count"
    log = tmp_path / ".factory" / "gate.jsonl"
    # passes on the first run, fails on the second
    cmd = f'echo x >> {counter}; [ "$(wc -l < {counter})" -lt 2 ]'
    ok, tail = run_gate(tmp_path, cmd, runs=3, log_file=log, feature_id="F1")
    assert not ok and "passed 1 of 2 runs" in tail
    lines = [json.loads(l) for l in log.read_text().splitlines()]
    assert [(l["run"], l["passed"]) for l in lines] == [(1, True), (2, False)]
    assert all(l["feature"] == "F1" and l["of"] == 3 and l["kind"] == "gate" for l in lines)


def test_gate_runs_config_default_and_override(tmp_path):
    assert Config().gate_runs == 3
    (tmp_path / "factory.toml").write_text('[factory]\ngate_runs = 5\n')
    assert Config.load(tmp_path).gate_runs == 5
