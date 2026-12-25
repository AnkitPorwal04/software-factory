#!/usr/bin/env python3
"""Claude Code PreToolUse hook. Exit 2 blocks the tool call; stderr goes back to Claude.

Uses the same rules as the Agent SDK factory (factory/guard.py), with the
allow lists from factory.toml. If the factory package cannot be imported the
hook blocks the call: a guard that is missing must not look like a guard that agrees.
"""
import json
import os
import sys

root = os.environ.get("CLAUDE_PROJECT_DIR", ".")
sys.path.insert(0, root)
try:
    from pathlib import Path

    from factory.config import Config
    from factory.guard import check_tool
except ImportError:
    print("The factory guard is not installed, so this tool call is blocked. "
          "Install it (see the README of github.com/itguruhaseeb/software-factory), "
          "or remove the hook from .claude/settings.json.", file=sys.stderr)
    sys.exit(2)

try:
    cfg = Config.load(Path(root))
except Exception as e:  # a broken factory.toml must not switch the guard off
    print(f"factory.toml cannot be read ({e}), so the default guard rules apply.", file=sys.stderr)
    cfg = Config()
data = json.load(sys.stdin)
verdict = check_tool(data.get("tool_name", ""), data.get("tool_input", {}) or {},
                     policy=cfg.policy(cwd=data.get("cwd") or root))
if not verdict.allowed:
    print(verdict.reason, file=sys.stderr)
    sys.exit(2)
sys.exit(0)
