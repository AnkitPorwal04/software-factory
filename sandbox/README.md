# Put a wall around the agent first

Run a write-capable agent only inside a wall. The guard in `factory/guard.py` is not that wall. It reads commands, and `python eval/run.py guard` shows the calls it still misses: it cannot read a script file before the agent runs it, and it cannot tell data in a web address from a normal download.

A git worktree is not a wall either. It separates the files of one run from the files of another. Every builder still runs as you, on your machine, with your credentials and your network.

## What the wall must do

| Check | What must be true inside the sandbox |
| --- | --- |
| Credentials | No secret in the environment or in the home folder. If the model key must be inside, name it, limit its scope and cap its spend |
| Protected | The paths that define the bar cannot be written: `factory.toml`, the CI files, the tests and data that existed before the run, and the installed factory code |
| Absent | Hidden tests are not inside at all |
| Network | Only the hosts on your list can be reached. The list is enforced outside the agent |
| Log | The audit log cannot be written from inside |

One more control stands outside the wall: CI runs the tests again on the merged result, on a runner that no agent touched, under a branch rule that no agent's token can change.

## Test your wall

`wall_check.py` tests the five checks from the inside. Run it as the user, and in the folder, that the agent will use.

```bash
python sandbox/wall_check.py \
  --protect factory.toml --protect .github/workflows --protect tests \
  --absent eval/tasks \
  --log /var/log/factory/audit.jsonl \
  --deny-host example.com:443 --allow-env ANTHROPIC_API_KEY
```

It exits with 0 only when all five checks pass. It exits with 1 when a check fails, and with 2 when a check had nothing to test. Run it outside any sandbox and it should fail. On a developer machine it usually fails all five.

## Ways to build the wall

- **A container or a virtual machine around the whole factory run.** This is the boundary. Mount only a copy of the repository. Mount the protected paths read-only. Give the container no host credentials. Send all traffic through a proxy that holds the allow list.
- **A microVM sandbox product, or a cloud sandbox.** The same five checks apply.
- **The shell sandbox of the agent harness, as a second layer.** The Claude Agent SDK can run shell commands in an operating system sandbox (`sandbox` in `ClaudeAgentOptions`). Its documentation states that this sandbox is not a security boundary, and that the file tools and the hooks run outside it. Use it inside the wall. Do not use it in place of the wall.

A starting point with Docker. It has not been validated by the maintainer on every platform, so let `wall_check.py` be the judge:

```bash
docker run --rm --network none --read-only --tmpfs /tmp -e HOME=/tmp/home -u "$(id -u):$(id -g)" \
  -v "$PWD":/work -v "$PWD/factory.toml":/work/factory.toml:ro -v "$PWD/tests":/work/tests:ro -w /work \
  python:3.12-slim python sandbox/wall_check.py --protect factory.toml --protect tests --deny-host example.com:443
```

`--network none` is enough for the wall check and for a gate that needs no network. A real factory run needs the model API, so replace it with a network whose only route out is your allow-list proxy.

## What was verified for this release

`wall_check.py` was run in two places on Linux. Outside any sandbox it failed all five checks. Inside a sandbox made from Linux namespaces, with an empty home folder, no network and read-only mounts for the protected paths, it passed all five, and the workspace stayed writable. The unit tests in `tests/test_wall_check.py` cover the logic of each check.
