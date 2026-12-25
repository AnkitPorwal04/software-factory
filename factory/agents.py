"""Agent backends: who does the work inside a station.

The orchestrator hands every station an AgentJob and gets a RunResult back.
factory.toml picks the backend with `agent = ...`:

  "claude"                 the Claude Agent SDK (the default)
  "scripted"               replays a script file. No model, no network, no money.
                           It drives the demo and the end-to-end tests.
  "package.module:func"    your own runner: an async function that takes an
                           AgentJob and returns a RunResult

Every backend goes through the same guard and writes the same audit log, so
the control plane is tested even when no model runs.
"""
from __future__ import annotations

import asyncio
import importlib
import json
import subprocess
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

from .config import Config
from .guard import Policy, check_tool
from .hooks import audit_record, build_hooks, write_audit


class AgentUnavailable(Exception):
    """The backend cannot run at all: not installed, not signed in, or no script. No try is used up."""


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


@dataclass
class AgentJob:
    role: str                 # "planner", "builder" or "inspector"
    task: str                 # the prompt for this run
    cwd: Path                 # where the agent works (a worktree for builders and inspectors)
    repo: Path                # the main repository
    cfg: Config
    tools: list[str]
    feature_id: str
    max_turns: int
    budget: float
    read_only: bool
    policy: Policy
    audit_file: Path
    output_format: dict | None = None


def prompt(name: str) -> str:
    return resources.files("factory.prompts").joinpath(f"{name}.md").read_text()


async def run_agent(job: AgentJob) -> RunResult:
    """Run one agent with the role's tools, hooks and budget, on the configured backend."""
    backend = (job.cfg.agent or "claude").strip()
    if backend == "claude":
        return await _run_claude(job)
    if backend == "scripted":
        return await _run_scripted(job)
    if ":" in backend:
        module, _, func = backend.partition(":")
        try:
            runner = getattr(importlib.import_module(module), func)
        except (ImportError, AttributeError) as e:
            raise AgentUnavailable(f'agent = "{backend}" cannot be loaded: {e}') from e
        return await runner(job)
    raise AgentUnavailable(f'agent = "{backend}" is not a known backend. Use "claude", "scripted" or "module:function".')


# ------------------------------------------------------------------ Claude Agent SDK

# HTTP statuses that say "not now", not "this run was wrong".
_TRY_LATER = {408, 409, 429, 500, 502, 503, 504, 529}
_SIGN_IN_WORDS = ("authentication error", "authentication_error", "invalid api key", "invalid x-api-key",
                  "not logged in", "signed in", "/login", "oauth token")


def api_failure(text: str, status: int | None, terminal: str | None) -> str | None:
    """Why the model API could not be used at all, or None when the run itself failed.

    A run that never reached the model says nothing about the feature, so it must
    not use up a try. A request the API rejected for its content (status 400, for
    example a prompt that is too long) is the run's own failure and stays one.
    """
    if status is None and terminal != "api_error":
        return None
    low = (text or "").lower()
    if status in (401, 403) or any(word in low for word in _SIGN_IN_WORDS):
        return ("The model API refused the credentials. Check ANTHROPIC_API_KEY (or your cloud provider settings), "
                "or sign in to the Claude Code CLI.")
    if "credit balance" in low:
        return "The model account has no credit left."
    if status in _TRY_LATER or status is None:
        code = f" (status {status})" if status else ""
        return f"The model API could not be reached or is overloaded{code}. Run again later."
    return None


async def _run_claude(job: AgentJob) -> RunResult:
    try:
        from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query
    except ImportError as e:
        raise AgentUnavailable("The Claude Agent SDK is not installed. Run: pip install claude-agent-sdk") from e

    opts = ClaudeAgentOptions(
        system_prompt=prompt(job.role),
        allowed_tools=job.tools,
        permission_mode="acceptEdits" if not job.read_only else "default",
        cwd=str(job.cwd),
        max_turns=job.max_turns,
        max_budget_usd=job.budget,
        model=job.cfg.model,
        hooks=build_hooks(job.audit_file, job.role, job.feature_id, job.read_only, policy=job.policy),
        output_format=job.output_format,
    )
    text, cost, structured, ok, turns, got_result, api_status, terminal = "", 0.0, None, False, 0, False, None, None

    async def consume():
        nonlocal text, cost, structured, ok, turns, got_result, api_status, terminal
        async for msg in query(prompt=job.task, options=opts):
            if isinstance(msg, ResultMessage):
                got_result = True
                text = msg.result or ""
                cost = msg.total_cost_usd or 0.0
                structured = msg.structured_output
                ok = not msg.is_error
                turns = getattr(msg, "num_turns", 0) or 0
                api_status = getattr(msg, "api_error_status", None)
                terminal = getattr(msg, "terminal_reason", None)

    stop = "done"
    try:
        await asyncio.wait_for(consume(), timeout=job.cfg.run_timeout_s)
        if not ok:
            stop = "error"
    except asyncio.TimeoutError:
        text = f"{job.role} hit the time limit of {job.cfg.run_timeout_s}s"
        stop = "time limit"
    except Exception as e:  # the SDK could not start or lost the CLI
        name = type(e).__name__
        if name in ("CLINotFoundError", "FileNotFoundError"):
            raise AgentUnavailable("The Claude Code CLI was not found. Run: npm install -g @anthropic-ai/claude-code") from e
        # After an error result the CLI exits with a failure, and the SDK raises what the result already said.
        api_status = api_status or getattr(e, "api_error_status", None)
        terminal = terminal or getattr(e, "terminal_reason", None)
        if not (got_result and not ok and name == "ResultError"):
            text = f"{job.role} run failed: {name}: {e}"
        ok, stop = False, "error"
    if not ok:
        reason = api_failure(text, api_status, terminal)
        if reason:
            said = f" The CLI said: {text.strip()[:300]}" if text.strip() else ""
            raise AgentUnavailable(reason + said)
    return RunResult(ok, text, cost, structured, role=job.role, turns=turns, stop=stop, cost_known=got_result)


# ------------------------------------------------------------------ scripted backend

def load_script(cfg: Config, repo: Path) -> tuple[dict, Path]:
    if not cfg.agent_script:
        raise AgentUnavailable('agent = "scripted" needs agent_script = "path/to/script.json" (or FACTORY_AGENT_SCRIPT).')
    path = Path(cfg.agent_script)
    if not path.is_absolute():
        path = repo / path
    if not path.exists():
        raise AgentUnavailable(f"The agent script {path} does not exist.")
    try:
        return json.loads(path.read_text()), path.parent
    except json.JSONDecodeError as e:
        raise AgentUnavailable(f"The agent script {path} is not valid JSON: {e}") from e


def _pick(script: dict, job: AgentJob) -> dict | None:
    """The script entry for this role, feature and try. A list holds one entry per try; the last one repeats."""
    section = script.get(job.role, {})
    entry = section if job.role == "planner" else section.get(job.feature_id)
    if entry is None:
        return None
    if isinstance(entry, list):
        counter = job.repo / ".factory" / "scripted_calls.json"
        counts = json.loads(counter.read_text()) if counter.exists() else {}
        key = f"{job.role}:{job.feature_id}"
        n = counts.get(key, 0)
        counts[key] = n + 1
        counter.parent.mkdir(parents=True, exist_ok=True)
        counter.write_text(json.dumps(counts))
        entry = entry[min(n, len(entry) - 1)] if entry else None
    return entry


def _do(action: dict, job: AgentJob, script_dir: Path) -> tuple[bool, str]:
    """Carry out one scripted tool call. Returns (it worked, a short line for the run text)."""
    tool = action.get("tool", "")
    if tool in ("Write", "Edit"):
        target = Path(action["file_path"])
        target = target if target.is_absolute() else job.cwd / target
        if tool == "Write":
            content = (script_dir / action["from"]).read_text() if "from" in action else action.get("content", "")
            if action.get("append") and target.exists():
                content = target.read_text() + content
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
            if action.get("executable"):
                target.chmod(0o755)
            return True, f"wrote {action['file_path']}"
        text = target.read_text() if target.exists() else ""
        if action.get("old_string", "") not in text:
            return False, f"edit of {action['file_path']} found no match"
        target.write_text(text.replace(action["old_string"], action.get("new_string", ""), 1))
        return True, f"edited {action['file_path']}"
    if tool == "Bash":
        try:
            out = subprocess.run(action["command"], shell=True, cwd=job.cwd, capture_output=True, text=True,
                                 timeout=int(action.get("timeout", 600)))
        except subprocess.TimeoutExpired:
            return False, f"$ {action['command']} -> timed out"
        tail = (out.stdout + out.stderr).strip()[-300:]
        return out.returncode == 0, f"$ {action['command']} -> exit {out.returncode}" + (f"\n{tail}" if tail else "")
    return True, f"{tool} {action.get('file_path', '')}".strip()  # Read, Glob, Grep: nothing to change


def _tool_input(action: dict) -> dict:
    return {k: v for k, v in action.items() if k in ("file_path", "command", "pattern", "path", "glob")}


def _guarded(action: dict, job: AgentJob, script_dir: Path, n: int) -> tuple[bool, str]:
    """One tool call through the guard and the audit log, as the SDK hooks do it."""
    tool, tool_input = action.get("tool", ""), _tool_input(action)
    call_id = f"scripted-{job.role}-{job.feature_id}-{n}"
    verdict = check_tool(tool, tool_input, job.read_only, policy=job.policy)
    if not verdict.allowed:
        write_audit(job.audit_file, audit_record(job.role, job.feature_id, tool, tool_input, call_id,
                                                 "scripted", blocked=True, reason=verdict.reason))
        return False, f"DENIED {tool}: {verdict.reason}"
    ok, line = _do(action, job, script_dir)
    write_audit(job.audit_file, audit_record(job.role, job.feature_id, tool, tool_input, call_id, "scripted"))
    return ok, line


def _scripted_sync(job: AgentJob, entry: dict, script_dir: Path) -> RunResult:
    lines, n = [], 0
    for action in entry.get("actions", []):
        n += 1
        _, line = _guarded(action, job, script_dir, n)
        lines.append(line)
    structured = None
    if job.role == "inspector":
        reasons = list(entry.get("reasons", []))
        for check in entry.get("checks", []):
            n += 1
            ok, line = _guarded({"tool": "Bash", "command": check["command"]}, job, script_dir, n)
            lines.append(line)
            if not ok:
                reasons.append(f"{check.get('name', check['command'])}: {line.splitlines()[-1][:300]}")
        verdict = "fail" if reasons else entry.get("verdict", "pass")
        structured = {"verdict": verdict, "reasons": reasons}
        lines.append(json.dumps(structured))
    return RunResult(True, "\n".join(lines), float(entry.get("cost", 0.0)), structured, role=job.role,
                     turns=int(entry.get("turns", n)), stop=entry.get("stop", "done"), cost_known=True)


async def _run_scripted(job: AgentJob) -> RunResult:
    script, script_dir = load_script(job.cfg, job.repo)
    entry = _pick(script, job)
    if entry is None:
        return RunResult(False, f"The agent script has no entry for {job.role} {job.feature_id}.", 0.0,
                         role=job.role, stop="error")
    return await asyncio.to_thread(_scripted_sync, job, entry, script_dir)
