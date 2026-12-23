"""The factory floor: intake, plan, build, inspect, gate.

The orchestrator is plain Python. It decides what runs, in what order,
and what counts as done. The agents do the work inside each station.
"""
from __future__ import annotations

import asyncio
import json
import subprocess
import time
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

from . import features as F
from . import gitops as G
from .config import Config
from .hooks import build_hooks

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


def prompt(name: str) -> str:
    return resources.files("factory.prompts").joinpath(f"{name}.md").read_text()


@dataclass
class RunResult:
    ok: bool
    text: str
    cost: float
    structured: dict | None = None
    role: str = ""
    turns: int = 0
    stop: str = ""  # "done", "error" or "time limit"
    cost_known: bool = True


async def run_agent(role: str, task: str, cwd: Path, cfg: Config, tools: list[str],
                    feature_id: str, max_turns: int, budget: float, read_only: bool,
                    output_format: dict | None = None) -> RunResult:
    """Run one agent with the role's tools, hooks and budget."""
    from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

    audit = cwd / ".factory" / "audit.jsonl"
    opts = ClaudeAgentOptions(
        system_prompt=prompt(role),
        allowed_tools=tools,
        permission_mode="acceptEdits" if not read_only else "default",
        cwd=str(cwd),
        max_turns=max_turns,
        max_budget_usd=budget,
        model=cfg.model,
        hooks=build_hooks(audit, role, feature_id, read_only, cfg.allowed_registries),
        output_format=output_format,
    )
    text, cost, structured, ok, turns, got_result = "", 0.0, None, False, 0, False

    async def consume():
        nonlocal text, cost, structured, ok, turns, got_result
        async for msg in query(prompt=task, options=opts):
            if isinstance(msg, ResultMessage):
                got_result = True
                text = msg.result or ""
                cost = msg.total_cost_usd or 0.0
                structured = msg.structured_output
                ok = not msg.is_error
                turns = getattr(msg, "num_turns", 0) or 0

    stop = "done"
    try:
        await asyncio.wait_for(consume(), timeout=cfg.run_timeout_s)
        if not ok:
            stop = "error"
    except asyncio.TimeoutError:
        text = f"{role} hit the time limit of {cfg.run_timeout_s}s"
        stop = "time limit"
    return RunResult(ok, text, cost, structured, role=role, turns=turns, stop=stop, cost_known=got_result)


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


def run_gate(cwd: Path, test_command: str, runs: int = 1,
             log_file: Path | None = None, feature_id: str = "") -> tuple[bool, str]:
    """The gate is code, not an agent: run the tests, read the exit code.

    With runs > 1 the tests run up to that many times. Every run must pass, so a
    flaky pass cannot flip a feature to passing. The gate stops at the first failed
    run. Each run is written to log_file (JSON lines) when one is given.
    """
    runs = max(1, int(runs))
    tail = ""
    for n in range(1, runs + 1):
        out = subprocess.run(test_command, shell=True, cwd=cwd, capture_output=True, text=True, timeout=1800)
        tail = (out.stdout + out.stderr)[-2000:]
        ok = out.returncode == 0
        if log_file is not None:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            with log_file.open("a") as f:
                f.write(json.dumps({"t": time.time(), "kind": "gate", "feature": feature_id,
                                    "run": n, "of": runs, "passed": ok, "exit": out.returncode}) + "\n")
        if not ok:
            if n > 1:
                tail = (f"Flaky: the tests passed {n - 1} of {n} runs, then failed. "
                        "Check timing and shared test data.\n" + tail)
            return False, tail
    return True, tail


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
                          cfg.builder_max_turns, cfg.builder_budget_usd, read_only=False)
    feats = F.load(repo)
    if not feats:
        raise SystemExit(f"Planner did not write a usable {F.FILE}: {res.text[:500]}")
    for f in feats:
        f.passes = False  # nothing starts as passing, whatever the planner wrote
    F.save(repo, feats)
    G.git(repo, "add", F.FILE, "progress.md", "init.sh", check=False)
    G.git(repo, "-c", "user.name=software-factory", "-c", "user.email=factory@localhost",
          "commit", "-m", f"factory: plan {len(feats)} features", check=False)
    log_progress(repo, f"PLAN wrote {len(feats)} features, all failing.")


async def build_inspect_gate(repo: Path, feat: F.Feature, cfg: Config, sem: asyncio.Semaphore,
                             runs: list[RunResult] | None = None) -> tuple[str, bool, str, float]:
    """Stations 03, 04 and 05 for one feature, in its own worktree.

    Every agent run is appended to `runs` (when given) for the cost report.
    """
    runs = runs if runs is not None else []
    async with sem:
        wt = G.add_worktree(repo, feat.id, cfg.base_branch)
        spent = 0.0
        try:
            before = F.load(wt)
            task = (
                f"FEATURE {feat.id}: {feat.description}\n"
                f"DONE RULES (all must hold):\n" + "\n".join(f"- {s}" for s in feat.steps) +
                (f"\n\nLAST TRY FAILED BECAUSE:\n{feat.last_reason}" if feat.last_reason else "")
            )
            b = await run_agent("builder", task, wt, cfg, BUILD_TOOLS, feat.id,
                                cfg.builder_max_turns, cfg.builder_budget_usd, read_only=False)
            spent += b.cost
            runs.append(b)
            problems = F.check_no_tampering(before, F.load(wt))
            if problems:
                return feat.id, False, "Feature list tampered: " + "; ".join(problems), spent
            G.commit_all(wt, f"factory: build {feat.id}")
            if not G.has_changes(wt, cfg.base_branch):
                return feat.id, False, "Builder made no change.", spent

            passed, tail = run_gate(wt, cfg.test_command, runs=cfg.gate_runs,
                                    log_file=repo / ".factory" / "gate.jsonl", feature_id=feat.id)
            if not passed:
                return feat.id, False, "Tests failed at the gate:\n" + tail, spent

            i = await run_agent("inspector", task + "\n\nInspect this feature now.", wt, cfg, INSPECT_TOOLS,
                                feat.id, cfg.inspector_max_turns, cfg.inspector_budget_usd, read_only=True,
                                output_format={"type": "json_schema", "schema": VERDICT_SCHEMA})
            spent += i.cost
            runs.append(i)
            verdict = i.structured or _parse_verdict(i.text)
            if not verdict or verdict.get("verdict") != "pass":
                reasons = "; ".join((verdict or {}).get("reasons", [])) or i.text[-800:]
                return feat.id, False, "Inspector failed it: " + reasons, spent

            # The gate, not the agent, flips the feature to passing, on the task branch.
            gated = F.load(wt)
            for g in gated:
                if g.id == feat.id:
                    g.passes, g.last_reason = True, ""
            F.save(wt, gated)
            G.commit_all(wt, f"factory: gate passed {feat.id}")
            branch = G.branch_for(feat.id)
            if cfg.merge == "local":
                G.merge_branch(repo, branch, f"factory: merge {feat.id}")
            return feat.id, True, f"passed tests and inspection on {branch}", spent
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


async def run(repo: Path, request: str | None) -> int:
    repo = repo.resolve()
    cfg = Config.load(repo)
    G.ignore_factory_dir(repo)
    if request:
        await intake_and_plan(repo, request, cfg)
    feats = F.load(repo)
    pending = {f.id for f in feats if not f.passes and G.branch_exists(repo, G.branch_for(f.id))}
    if pending:
        print("Waiting for review, skipped: " + ", ".join(sorted(pending)))
    todo = F.next_failing([f for f in feats if f.id not in pending], cfg.max_features_per_run, cfg.max_tries)
    if not todo:
        print("Nothing to build: every feature passes or is out of tries.")
        return 0
    sem = asyncio.Semaphore(cfg.parallel_builders)
    runs: dict[str, list[RunResult]] = {f.id: [] for f in todo}
    results = await asyncio.gather(*(build_inspect_gate(repo, f, cfg, sem, runs[f.id]) for f in todo))

    by_id = {f.id: f for f in feats}
    total = 0.0
    for fid, ok, note, cost in results:
        f = by_id[fid]
        total += cost
        f.tries += 1
        if ok and cfg.merge == "local":
            f.passes = True  # merged: the gate's flip is now on the base branch
        f.last_reason = "" if ok else note[:1500]
        if not ok:
            G.git(repo, "branch", "-D", G.branch_for(fid), check=False)  # failed work never waits for review
        log_progress(repo, f"{'PASS' if ok else 'FAIL'} {fid}: {note.splitlines()[0]}")
        print(f"{'PASS' if ok else 'FAIL'} {fid}: {note.splitlines()[0]}")
    write_cost_report(repo, [(fid, r, ok) for fid, ok, _, _ in results for r in runs[fid]])
    F.save(repo, feats)
    G.git(repo, "add", F.FILE, "progress.md", check=False)
    G.git(repo, "-c", "user.name=software-factory", "-c", "user.email=factory@localhost",
          "commit", "-m", "factory: run log", check=False)
    print(f"Spent about {total:.2f} USD on {len(todo)} features.")
    return 0 if all(r[1] for r in results) else 1
