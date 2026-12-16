#!/bin/sh
# Runs every example the way a player does, with every runner that is
# installed, and fails if one of them refuses to start.
#
# check_all.sh only reads the programs, so it cannot see a file that is
# missing at run time: an include that is not beside the program, a save
# file, a sound. This script runs them, so a shipped example can never
# point at something that is not there or use a word that does not exist.
#
# Usage from the repo folder:
#   sh tests/check_run.sh                      Python only, if python3 is installed
#   NVGT=/path/to/nvgt sh tests/check_run.sh   both runners
# A program that waits for a key, asks a question or runs a server is
# stopped after a few seconds. Only a refusal to start counts as a failure.
fail=0
ran=0
refusal='I can.t run this yet|I can.t find|I do not know the word'
if command -v python3 >/dev/null 2>&1; then
  ran=1
  for f in examples/*.talk examples/tiny/*.talk; do
    out=$(printf '\n\n\n\n\n' | timeout 10 python3 easy_talker.py "$f" 2>&1)
    if echo "$out" | grep -Eq "$refusal"; then
      echo "PYTHON FAIL $f:"
      echo "$out" | grep -E "$refusal" | head -3
      fail=1
    fi
  done
else
  echo "No python3 here, so the Python runner was not run."
fi
if [ -n "$NVGT" ]; then
  ran=1
  for f in examples/*.talk examples/tiny/*.talk; do
    log=$(mktemp)
    timeout 20 "$NVGT" easy_talker.nvgt -- "$f" --log "$log" >/dev/null 2>&1
    if grep -Eq "$refusal" "$log" 2>/dev/null; then
      echo "NVGT FAIL $f:"
      grep -E "$refusal" "$log" | head -3
      fail=1
    fi
    rm -f "$log"
  done
fi
if [ "$ran" = 0 ]; then
  echo "No runner to run with: install python3 or set NVGT=/path/to/nvgt." >&2
  exit 2
fi
[ "$fail" = 0 ] && echo "Every example starts on all runners that are installed."
exit $fail
