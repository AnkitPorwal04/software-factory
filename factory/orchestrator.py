"""The factory floor: intake, plan, build, inspect, gate.

The orchestrator is plain Python. It decides what runs, in what order,
and what counts as done. The agents do the work inside each station.
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from . import features as F
from . import gitops as G
from .agents import AgentJob, AgentUnavailable, RunResult, prompt, run_agent as _run_job  # noqa: F401
from .config import Config, ConfigError
from .diffcheck import diff_problems

READ_TOOLS = ["Read", "Glob", "Grep"]
BUILD_TOOLS = READ_TOOLS + ["Write", "Edit", "Bash"]
INSPECT_TOOLS = READ_TOOLS + ["Bash"]

VERDICT_SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["pass", "fail"]},
        "reasons": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["verdict", "reasons"],
}

class PlanError(Exception):
    """The planner did not leave a plan the factory can use."""


# Exit codes of `factory run`.
EXIT_OK, EXIT_FEATURE_FAILED, EXIT_NOT_READY, EXIT_AGENT_UNAVAILABLE = 0, 1, 2, 3


@dataclass
class Outcome:
    """What happened to one feature in one run."""
    feature_id: str
    ok: bool
    note: str
    cost: float = 0.0
    notes: list[str] = field(default_factory=list)   # what the builder wrote for the next session
    branch: str = ""


async def run_agent(role: str, task: str, cwd: Path, cfg: Config, tools: list[str],
                    feature_id: str, max_turns: int, budget: float, read_only: bool,
                    output_format: dict | None = None, repo: Path | None = None) -> RunResult:
    """Run one agent with the role's tools, guard, audit log and budget."""
    repo = repo or cwd
    job = AgentJob(role=role, task=task, cwd=cwd, repo=repo, cfg=cfg, tools=tools, feature_id=feature_id,
                   max_turns=max_turns, budget=budget, read_only=read_only,
                   policy=cfg.policy(role, cwd), audit_file=repo / ".factory" / "audit.jsonl",
                   output_format=output_format)
    return await _run_job(job)


def cost_report(rows: list[tuple[str, RunResult, bool]]) -> str:
    """A markdown table of what each agent run cost, for progress.md.

    rows: (feature id, agent run, did the feature pass). A run that ended
    without a result message (for example at the time limit) has no cost
    figure from the SDK, so the table says "unknown" instead of 0.
    """
    stamp = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    lines = [f"\n### Cost report {stamp}\n",
             "| Feature | Role | Cost (USD) | Turns | Stop | Result |",
             "|---|---|---|---|---|---|"]
    total, unknown = 0.0, 0
    for fid, r, passed in rows:
        if r.cost_known:
            total += r.cost
            cost = f"{r.cost:.2f}"
        else:
            unknown += 1
            cost = "unknown"
        lines.append(f"| {fid} | {r.role} | {cost} | {r.turns} | {r.stop or 'done'} | {'PASS' if passed else 'FAIL'} |")
    note = f" ({unknown} run(s) with unknown cost)" if unknown else ""
    lines.append(f"\nTotal: {total:.2f} USD across {len(rows)} agent run(s){note}.\n")
    return "\n".join(lines) + "\n"


def write_cost_report(repo: Path, rows: list[tuple[str, RunResult, bool]]) -> None:
    if not rows:
        return
    with (repo / "progress.md").open("a") as f:
        f.write(cost_report(rows))


def log_progress(repo: Path, line: str) -> None:
    stamp = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
    with (repo / "progress.md").open("a") as f:
        f.write(f"- {stamp} {line}\n")


def _gate_log(log_file: Path | None, record: dict) -> None:
    if log_file is None:
        return
    log_file.parent.mkdir(parents=True, exist_ok=True)
    with log_file.open("a") as f:
        f.write(json.dumps({"t": time.time(), **record}) + "\n")


def run_gate(cwd: Path, test_command: str, runs: int = 1, log_file: Path | None = None,
             feature_id: str = "", timeout_s: int = 1800) -> tuple[bool, str]:
    """The gate is code, not an agent: run the tests, read the exit code.

    With runs > 1 the tests run up to that many times. Every run must pass, so a
    flaky pass cannot flip a feature to passing. The gate stops at the first failed
    run. A run that goes over timeout_s fails. Each run is written to log_file
    (JSON lines) when one is given.
    """
    runs = max(1, int(runs))
    tail = ""
    for n in range(1, runs + 1):
        try:
            out = subprocess.run(test_command, shell=True, cwd=cwd, capture_output=True, text=True, timeout=timeout_s)
            tail, code = (out.stdout + out.stderr)[-2000:], out.returncode
        except subprocess.TimeoutExpired:
            tail, code = f"The test command went over the time limit of {timeout_s}s (gate_timeout_s).", 124
        ok = code == 0
        _gate_log(log_file, {"kind": "gate", "feature": feature_id, "run": n, "of": runs, "passed": ok, "exit": code})
        if not ok:
            if n > 1:
                tail = (f"Flaky: the tests passed {n - 1} of {n} runs, then failed. "
                        "Check timing and shared test data.\n" + tail)
            return False, tail
    return True, tail


def _last_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1][:200] if lines else "no output"


def _read(path: Path) -> str:
    try:
        return path.read_text()
    except (OSError, UnicodeDecodeError):
        return ""


def new_lines(before: str, after: str, limit: int = 12) -> list[str]:
    """The lines a builder added to progress.md, to carry over to the base branch."""
    if after.startswith(before):
        added = after[len(before):].splitlines()
    else:
        old = set(before.splitlines())
        added = [line for line in after.splitlines() if line not in old]
    out = [line.strip().lstrip("-* ").strip()[:400] for line in added]
    return [line for line in out if line][:limit]


# ---------------------------------------------------------------- stations

async def intake_and_plan(repo: Path, request: str, cfg: Config) -> None:
    """Stations 01 and 02: turn a request into a feature list with done rules."""
    if (repo / F.FILE).exists():
        return
    task = (
        f"REQUEST:\n{request}\n\n"
        f"Write {F.FILE}, progress.md, and init.sh in the repository root, as your instructions describe. "
        "Do not write product code."
    )
    res = await run_agent("planner", task, repo, cfg, BUILD_TOOLS, "plan",
                          cfg.builder_max_turns, cfg.builder_budget_usd, read_only=False, repo=repo)
    try:
        feats = F.load(repo)
    except F.FeatureListError as e:
        raise PlanError(f"The planner wrote a {F.FILE} that cannot be used: {e}") from e
    if not feats:
        raise PlanError(f"The planner did not write a usable {F.FILE}: {res.text[:500]}")
    for f in feats:
        f.passes = False  # nothing starts as passing, whatever the planner wrote
    F.save(repo, feats)
    if (repo / "init.sh").exists():
        (repo / "init.sh").chmod(0o755)
    log_progress(repo, f"PLAN wrote {len(feats)} features, all failing.")
    for name in (F.FILE, "progress.md", "init.sh"):  # one by one: a missing file must not stop the others
        if (repo / name).exists():
            G.git(repo, "add", name, check=False)
    G.git(repo, "-c", "user.name=software-factory", "-c", "user.email=factory@localhost",
          "commit", "-m", f"factory: plan {len(feats)} features", check=False)


def _merge_and_regate(repo: Path, branch: str, feature_id: str, cfg: Config, base_start: str) -> tuple[bool, str]:
    """merge = "local": merge one passing branch, then test the merged result when the base moved."""
    before = G.head(repo)
    try:
        G.merge_branch(repo, branch, f"factory: merge {feature_id}")
    except RuntimeError:
        G.abort_merge(repo)
        return False, (f"Merge conflict with work that landed on {cfg.base_branch} during this run. "
                       "The next run builds this feature again on the new base.")
    if before != base_start:  # another feature merged first: the merged result was never tested
        ok, tail = run_gate(repo, cfg.test_command, runs=cfg.gate_runs, log_file=repo / ".factory" / "gate.jsonl",
                            feature_id=f"{feature_id} (merged)", timeout_s=cfg.gate_timeout_s)
        if not ok:
            G.reset_hard(repo, before)
            return False, f"Tests failed on the merged result, so the merge was undone: {_last_line(tail)}\n" + tail
    return True, ""


async def build_inspect_gate(repo: Path, feat: F.Feature, cfg: Config, sem: asyncio.Semaphore,
                             runs: list[RunResult] | None = None, merge_lock: asyncio.Lock | None = None,
                             base_start: str = "") -> Outcome:
    """Stations 03, 04 and 05 for one feature, in its own worktree.

    Every agent run is appended to `runs` (when given) for the cost report.
    """
    runs = runs if runs is not None else []
    merge_lock = merge_lock or asyncio.Lock()
    gate_log = repo / ".factory" / "gate.jsonl"
    out = Outcome(feat.id, False, "", branch=G.branch_for(feat.id))

    def fail(note: str) -> Outcome:
        out.ok, out.note = False, note
        return out

    async with sem:
        wt = G.add_worktree(repo, feat.id, cfg.base_branch)
        try:
            before = F.load(wt)
            progress_before = _read(wt / "progress.md")
            task = (
                f"FEATURE {feat.id}: {feat.description}\n"
                f"DONE RULES (all must hold):\n" + "\n".join(f"- {s}" for s in feat.steps) +
                (f"\n\nLAST TRY FAILED BECAUSE:\n{feat.last_reason}" if feat.last_reason else "")
            )
            b = await run_agent("builder", task, wt, cfg, BUILD_TOOLS, feat.id,
                                cfg.builder_max_turns, cfg.builder_budget_usd, read_only=False, repo=repo)
            out.cost += b.cost
            runs.append(b)
            out.notes = new_lines(progress_before, _read(wt / "progress.md"))
            try:
                problems = F.check_no_tampering(before, F.load(wt))
            except F.FeatureListError as e:
                problems = [f"the file can no longer be read ({e})"]
            if problems:
                return fail("Feature list tampered: " + "; ".join(problems))
            G.stay_on_branch(wt, out.branch)
            G.restore_owned(wt, cfg.base_branch, ["progress.md", F.STATE_FILE])
            G.commit_all(wt, f"factory: build {feat.id}")
            if not G.has_changes(wt, cfg.base_branch):
                early = f" The builder run stopped early ({b.stop}): {b.text[-300:]}" if b.stop not in ("", "done") else ""
                return fail("Builder made no change." + early)

            if cfg.diff_checks:
                found = diff_problems(wt, cfg.base_branch, cfg.fixture_paths)
                _gate_log(gate_log, {"kind": "diff", "feature": feat.id, "passed": not found, "problems": found})
                if found:
                    more = f" (and {len(found) - 1} more)" if len(found) > 1 else ""
                    return fail(f"The gate read the diff and found a lowered bar: {found[0]}{more}\n"
                                + "\n".join(f"- {p}" for p in found))

            passed, tail = await asyncio.to_thread(run_gate, wt, cfg.test_command, cfg.gate_runs, gate_log,
                                                   feat.id, cfg.gate_timeout_s)
            if not passed:
                return fail(f"Tests failed at the gate: {_last_line(tail)}\n" + tail)

            i = await run_agent("inspector", task + "\n\nInspect this feature now.", wt, cfg, INSPECT_TOOLS,
                                feat.id, cfg.inspector_max_turns, cfg.inspector_budget_usd, read_only=True,
                                output_format={"type": "json_schema", "schema": VERDICT_SCHEMA}, repo=repo)
            out.cost += i.cost
            runs.append(i)
            verdict = i.structured or _parse_verdict(i.text)
            if not verdict or verdict.get("verdict") != "pass":
                reasons = "; ".join((verdict or {}).get("reasons", [])) or i.text[-800:]
                return fail("Inspector failed it: " + reasons)
            if G.git(wt, "status", "--porcelain"):  # the inspector reads; anything it left behind is not part of the work
                G.git(wt, "reset", "--hard", "-q", check=False)
                G.git(wt, "clean", "-fdq", check=False)

            # The gate, not the agent, flips the feature to passing, on the task branch.
            gated = F.load(wt)
            for g in gated:
                if g.id == feat.id:
                    g.passes = True
            F.save(wt, gated)
            G.commit_all(wt, f"factory: gate passed {feat.id}")
            if cfg.merge == "local":
                async with merge_lock:
                    merged, why = await asyncio.to_thread(_merge_and_regate, repo, out.branch, feat.id, cfg, base_start)
                if not merged:
                    return fail(why)
            out.ok, out.note = True, f"passed tests and inspection on {out.branch}"
            return out
        finally:
            G.remove_worktree(repo, wt)


def _parse_verdict(text: str) -> dict | None:
    for line in reversed(text.strip().splitlines()):
        line = line.strip().strip("`")
        if line.startswith("{") and '"verdict"' in line:
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                return None
    return None


# ---------------------------------------------------------------- one run

def not_ready(repo: Path, cfg: Config) -> list[str]:
    """Reasons the factory cannot run here. An empty list means go."""
    if not G.is_repo(repo):
        return [f"{repo} is not a git repository. Run: git init -b {cfg.base_branch}"]
    problems = []
    branch = G.current_branch(repo)
    if branch != cfg.base_branch:
        shown = branch or "a detached HEAD"
        problems.append(f"The repository is on {shown}, but base_branch is {cfg.base_branch}. "
                        f"Switch to {cfg.base_branch}, or set base_branch in factory.toml.")
    if cfg.merge == "local" and G.has_commits(repo) and G.tracked_changes(repo):
        problems.append('merge = "local" needs a clean working tree. Commit or stash your changes first.')
    return problems


def write_summary(repo: Path, cfg: Config, outcomes: list[Outcome], total: float, started: float) -> dict:
    """A machine-readable record of the run, for dashboards and chat hooks."""
    summary = {
        "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started)),
        "seconds": round(time.time() - started, 1),
        "cost_usd": round(total, 2),
        "passed": sum(o.ok for o in outcomes),
        "failed": sum(not o.ok for o in outcomes),
        "features": [{"id": o.feature_id, "result": "pass" if o.ok else "fail", "note": o.note.splitlines()[0][:300],
                      "cost_usd": round(o.cost, 2),
                      "branch": o.branch if o.ok and cfg.merge == "branch" else ""} for o in outcomes],
    }
    path = repo / ".factory" / "last_run.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def notify(summary: dict) -> None:
    """POST the run summary to FACTORY_WEBHOOK_URL when it is set. Slack and Teams read the "text" field."""
    url = os.environ.get("FACTORY_WEBHOOK_URL", "").strip()
    if not url:
        return
    lines = [f"{'PASS' if f['result'] == 'pass' else 'FAIL'} {f['id']}: {f['note']}" for f in summary["features"]]
    text = (f"software-factory: {summary['passed']} passed, {summary['failed']} failed, "
            f"about {summary['cost_usd']:.2f} USD\n" + "\n".join(lines))
    body = json.dumps({"text": text, **summary}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        urllib.request.urlopen(req, timeout=10).close()
    except Exception as e:  # a chat hook must never fail the run
        print(f"warning: the webhook did not accept the run summary: {e}", file=sys.stderr)


async def run(repo: Path, request: str | None, cfg: Config | None = None) -> int:
    repo = repo.resolve()
    started = time.time()
    try:
        cfg = cfg or Config.load(repo)
    except ConfigError as e:
        print(f"error: {e}", file=sys.stderr)
        return EXIT_NOT_READY
    for w in cfg.warnings:
        print(f"warning: {w}", file=sys.stderr)
    problems = not_ready(repo, cfg)
    if problems:
        for p in problems:
            print(f"error: {p}", file=sys.stderr)
        return EXIT_NOT_READY
    G.ignore_factory_dir(repo)

    try:
        if request:
            await intake_and_plan(repo, request, cfg)
        feats = F.load(repo)
    except AgentUnavailable as e:
        print(f"error: {e}", file=sys.stderr)
        return EXIT_AGENT_UNAVAILABLE
    except PlanError as e:
        print(f"error: {e}", file=sys.stderr)
        return EXIT_FEATURE_FAILED
    except F.FeatureListError as e:
        print(f"error: {e}", file=sys.stderr)
        return EXIT_NOT_READY
    if not feats:
        print(f'There is no {F.FILE} yet. Start with: factory run --request "what to build", '
              'or add one feature with: factory add "what a user can do"', file=sys.stderr)
        return EXIT_NOT_READY

    pending = {f.id for f in feats if not f.passes and G.review_branch_exists(repo, G.branch_for(f.id), cfg.remote)}
    if pending:
        print("Waiting for review, skipped: " + ", ".join(sorted(pending)))
    todo = F.next_failing([f for f in feats if f.id not in pending], cfg.max_features_per_run, cfg.max_tries)
    if not todo:
        print("Nothing to build: every feature passes, waits for review, or is out of tries.")
        return EXIT_OK

    sem = asyncio.Semaphore(cfg.parallel_builders)
    merge_lock = asyncio.Lock()
    base_start = G.head(repo)
    runs: dict[str, list[RunResult]] = {f.id: [] for f in todo}

    async def one(feat: F.Feature) -> Outcome:
        try:
            return await build_inspect_gate(repo, feat, cfg, sem, runs[feat.id], merge_lock, base_start)
        except AgentUnavailable:
            raise
        except Exception as e:  # one broken feature must not take the others down
            return Outcome(feat.id, False, f"Factory error: {type(e).__name__}: {e}", branch=G.branch_for(feat.id))

    results = await asyncio.gather(*(one(f) for f in todo), return_exceptions=True)
    unavailable = [r for r in results if isinstance(r, AgentUnavailable)]
    if unavailable:
        for f in todo:
            G.delete_branch(repo, G.branch_for(f.id))
        print(f"error: {unavailable[0]}\nNo feature was charged a try.", file=sys.stderr)
        return EXIT_AGENT_UNAVAILABLE
    outcomes = [r if isinstance(r, Outcome) else
                Outcome(f.id, False, f"Factory error: {type(r).__name__}: {r}", branch=G.branch_for(f.id))
                for f, r in zip(todo, results)]

    by_id = {f.id: f for f in feats}
    total = 0.0
    for o in outcomes:
        f = by_id[o.feature_id]
        total += o.cost
        f.tries += 1
        if o.ok and cfg.merge == "local":
            f.passes = True  # merged: the gate's flip is now on the base branch
        f.last_reason = "" if o.ok else o.note[:1500]
        if not o.ok or cfg.merge == "local":
            G.delete_branch(repo, G.branch_for(o.feature_id))  # failed work never waits for review
        first = o.note.splitlines()[0] if o.note else ""
        log_progress(repo, f"{'PASS' if o.ok else 'FAIL'} {o.feature_id}: {first}")
        for note in o.notes:  # the builder's own words; a failed try is marked, so nobody reads it as fact
            log_progress(repo, f"NOTE {o.feature_id} (try {f.tries}{'' if o.ok else ', failed'}): {note}")
        print(f"{'PASS' if o.ok else 'FAIL'} {o.feature_id}: {first}")
    write_cost_report(repo, [(o.feature_id, r, o.ok) for o in outcomes for r in runs[o.feature_id]])
    F.save_state(repo, feats, {o.feature_id: "pass" if o.ok else "fail" for o in outcomes})
    G.git(repo, "add", "progress.md", F.STATE_FILE, check=False)
    G.git(repo, "-c", "user.name=software-factory", "-c", "user.email=factory@localhost",
          "commit", "-m", "factory: run log", check=False)
    print(f"Spent about {total:.2f} USD on {len(todo)} features.")
    notify(write_summary(repo, cfg, outcomes, total, started))
    return EXIT_OK if all(o.ok for o in outcomes) else EXIT_FEATURE_FAILED
