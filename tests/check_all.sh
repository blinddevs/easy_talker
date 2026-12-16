#!/bin/sh
# Checks every example with every runner that is installed.
# Usage from the repo folder:
#   sh tests/check_all.sh                      Python only, if python3 is installed
#   NVGT=/path/to/nvgt sh tests/check_all.sh   both runners
# It fails if a runner is present and a check fails, and it fails if no
# runner is present at all, so it can never pass by doing nothing.
fail=0
ran=0
if command -v python3 >/dev/null 2>&1; then
  ran=1
  for f in examples/*.talk examples/tiny/*.talk; do
    out=$(python3 easy_talker.py --check "$f" 2>&1 | head -1)
    case "$out" in
      "All good."*) ;;
      *) echo "PYTHON FAIL $f: ${out:-no output}"; fail=1 ;;
    esac
  done
else
  echo "No python3 here, so the Python runner was not checked."
fi
if [ -n "$NVGT" ]; then
  ran=1
  for f in examples/*.talk examples/tiny/*.talk; do
    log=$(mktemp)
    "$NVGT" easy_talker.nvgt -- "$f" --check --log "$log" >/dev/null 2>&1
    out=$(head -1 "$log")
    rm -f "$log"
    case "$out" in
      "All good."*) ;;
      *) echo "NVGT FAIL $f: ${out:-no log written}"; fail=1 ;;
    esac
  done
fi
if [ "$ran" = 0 ]; then
  echo "No runner to check with: install python3 or set NVGT=/path/to/nvgt." >&2
  exit 2
fi
[ "$fail" = 0 ] && echo "All examples pass on all runners that are installed."
exit $fail
