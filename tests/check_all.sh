#!/bin/sh
# Checks every example with both runners.
# Usage from the repo folder:  NVGT=/path/to/nvgt sh tests/check_all.sh
# Without NVGT set, only the Python runner is used.
fail=0
for f in examples/*.talk; do
  out=$(python3 easy_talker.py --check "$f" 2>&1 | head -1)
  case "$out" in
    "All good."*) ;;
    *) echo "PYTHON FAIL $f: $out"; fail=1 ;;
  esac
  if [ -n "$NVGT" ]; then
    log=$(mktemp)
    "$NVGT" easy_talker.nvgt -- "$f" --check --log "$log" >/dev/null 2>&1
    out=$(head -1 "$log")
    rm -f "$log"
    case "$out" in
      "All good."*) ;;
      *) echo "NVGT FAIL $f: $out"; fail=1 ;;
    esac
  fi
done
if [ "$fail" = 0 ]; then echo "All examples pass on all runners."; fi
exit $fail
