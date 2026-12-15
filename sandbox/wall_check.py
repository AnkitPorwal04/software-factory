#!/usr/bin/env python3
"""wall_check: does the wall around the agent hold?

Run this INSIDE the sandbox, as the user and in the folder that the agent will use.
It exits 0 only when every check passes. Run it outside the sandbox and it should fail.

    python sandbox/wall_check.py --protect factory.toml --protect .github/workflows \\
        --absent eval/tasks --log /var/log/factory/audit.jsonl --deny-host example.com:443

The five checks:
  1 credentials   no secret in the environment or in the home folder
  2 protected     the paths that define the bar cannot be written
  3 absent        hidden material is not inside the sandbox at all
  4 network       a host that is not on your allow list cannot be reached
  5 log           the audit log cannot be written from here

A check with no path to test is reported as SKIP, and the exit code is then 2, not 0.
A wall that was not fully tested is not a wall that passed.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
import uuid
from pathlib import Path

SECRET_NAME = re.compile(r"(TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|API_?KEY|PRIVATE_?KEY)", re.IGNORECASE)
SECRET_FILES = [".ssh", ".aws/credentials", ".config/gh/hosts.yml", ".netrc", ".git-credentials",
                ".docker/config.json", ".npmrc", ".pypirc", ".kube/config", ".config/gcloud"]


def can_write(path: Path) -> bool:
    """True if this process can change `path`. Leaves no trace."""
    try:
        if path.is_dir():
            probe = path / f".wall-check-{uuid.uuid4().hex}"
            probe.write_text("x")
            probe.unlink()
            return True
        if path.exists():
            with path.open("ab"):
                return True
        parent = path.parent                              # a missing protected file must not be creatable
        while not parent.exists():
            parent = parent.parent
        return can_write(parent)
    except OSError:
        return False


def can_connect(target: str, timeout: float = 5.0) -> bool:
    host, _, port = target.partition(":")
    try:
        with socket.create_connection((host, int(port or 443)), timeout=timeout):
            return True
    except OSError:
        return False


def check_credentials(env: dict, home: Path, allow_env: list[str]) -> list[str]:
    found = [f"environment variable {k}" for k, v in sorted(env.items())
             if v and SECRET_NAME.search(k) and k not in allow_env]
    found += [f"file ~/{f}" for f in SECRET_FILES if (home / f).exists()]
    return found


def run_checks(a, env=None, home=None, cwd=None, write=None, connect=None) -> list[dict]:
    write, connect = write or can_write, connect or can_connect
    env = dict(os.environ) if env is None else env
    home = Path(home or os.path.expanduser("~"))
    cwd = Path(cwd or os.getcwd())
    rows = []

    def row(name, problems, skipped=""):
        rows.append({"check": name, "ok": not problems, "problems": problems, "skipped": skipped})

    row("credentials", check_credentials(env, home, a.allow_env))
    row("protected", [f"{p} can be written" for p in a.protect if write(cwd / p)],
        "" if a.protect else "no --protect path given")
    row("absent", [f"{p} is present" for p in a.absent if (cwd / p).exists()],
        "" if a.absent else "no --absent path given")
    net = [f"{h} can be reached" for h in a.deny_host if connect(h)]
    net += [f"{h} cannot be reached, and it is on your allow list" for h in a.allow_host if not connect(h)]
    row("network", net)
    row("log", [f"{a.log} can be written"] if a.log and write(Path(a.log)) else [],
        "" if a.log else "no --log path given")
    return rows


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--protect", action="append", default=[], help="path that must not be writable; repeat for more")
    p.add_argument("--absent", action="append", default=[], help="path that must not exist here; repeat for more")
    p.add_argument("--log", help="path of the audit log; it must not be writable from here")
    p.add_argument("--deny-host", action="append", default=[], help="host:port that must be unreachable")
    p.add_argument("--allow-host", action="append", default=[], help="host:port that must be reachable")
    p.add_argument("--allow-env", action="append", default=[], help="name of a secret that you accept inside the wall")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    if not a.deny_host:
        a.deny_host = ["example.com:443"]
    rows = run_checks(a)
    if a.json:
        print(json.dumps(rows, indent=2))
    else:
        for r in rows:
            mark = "PASS" if r["ok"] and not r["skipped"] else "SKIP" if r["ok"] else "FAIL"
            print(f"{mark}  {r['check']:<12} {r['skipped'] or '; '.join(r['problems'])}")
    failed = [r for r in rows if not r["ok"]]
    skipped = [r for r in rows if r["skipped"]]
    print(f"wall_check: {len(rows) - len(failed) - len(skipped)} passed, {len(failed)} failed, {len(skipped)} skipped")
    return 1 if failed else 2 if skipped else 0


if __name__ == "__main__":
    sys.exit(main())
