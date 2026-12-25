#!/usr/bin/env bash
# One entry point for every agent and every person.
set -euo pipefail
case "${1:-test}" in
  setup) echo "nothing to install: the tests use the standard library" ;;
  test)  python3 -m unittest discover -s tests -t . -q ;;   # the gate: exit 0 only when every test passes
  dev)   python3 -c "import tally; print(tally.__doc__)" ;;
  *) echo "usage: ./init.sh setup|test|dev"; exit 2 ;;
esac
