#!/usr/bin/env bash
# One entry point for every agent and every person. Adjust the three commands.
set -euo pipefail
case "${1:-test}" in
  setup) echo "install dependencies here" ;;
  test)  echo "run the full test suite here"; exit 1 ;;   # replace: must exit 0 only when all tests pass
  dev)   echo "start the app here" ;;
  *) echo "usage: ./init.sh setup|test|dev"; exit 2 ;;
esac
