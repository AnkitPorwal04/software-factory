# Security

## What the guard is, and what it is not

The guard (`factory/guard.py`) reads every tool call before it runs and blocks the ones on its lists. It stops accidents and explains each refusal. **It is not a security boundary.** An agent that runs commands as you, on your machine, with your network, can do what you can do.

Run the factory inside a container, a microVM or a cloud sandbox, with:

- no credentials inside, apart from a model key with a spend cap
- a network allow list that is enforced outside the agent
- `factory.toml`, the CI files and the tests that existed before the run mounted read-only

`sandbox/wall_check.py` tests those points from the inside. `sandbox/README.md` explains each one.

## Known limits

`python eval/run.py guard` prints what the guard blocks and what it misses. The known limits of any guard that reads commands are in issue 27: script files, data in the address of a plain GET, and code that the tests run.

## Report a problem

If you find a way past the guard, the gate or the tamper check:

- For a miss that is a limit of pattern matching, open an issue with the **Guard miss** template. A replay case helps most.
- For anything that puts users at risk when it is public, such as a way to run code through the factory's own files, use **Report a vulnerability** on the Security tab of this repository when that button is there. If it is not, open an issue that says only that you have a security report, with no details, and the maintainer will set up a private channel.

You will get a reply as soon as the maintainer has read it. This is a small project, so there is no fixed response time yet.

## Supported versions

Only the latest release gets fixes.
