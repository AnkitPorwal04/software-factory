#!/usr/bin/env python3
"""Claude Code Stop hook: "done" means the tests pass.

When the agent tries to stop, run the test command. If it fails, exit 2:
Claude Code keeps the agent working and shows it the failing output.
stop_hook_active is true when the agent is already continuing because of
this hook; after that one extra round we let it stop, so it cannot loop forever.
"""
import json
import os
import subprocess
import sys

data = json.load(sys.stdin)
if data.get("stop_hook_active"):
    sys.exit(0)

root = os.environ.get("CLAUDE_PROJECT_DIR", ".")
cmd = os.environ.get("FACTORY_TEST_COMMAND", "./init.sh test")
if not os.path.exists(os.path.join(root, "init.sh")) and cmd == "./init.sh test":
    sys.exit(0)  # no test command yet: nothing to gate

out = subprocess.run(cmd, shell=True, cwd=root, capture_output=True, text=True, timeout=1800)
if out.returncode != 0:
    tail = (out.stdout + out.stderr)[-1500:]
    print(f"Not done: `{cmd}` failed. Fix it before you stop.\n{tail}", file=sys.stderr)
    sys.exit(2)
sys.exit(0)
