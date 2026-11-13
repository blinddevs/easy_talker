#!/bin/sh
# Checks that broken scripts get friendly errors on both runners.
# Usage from the repo folder:  NVGT=/path/to/nvgt sh tests/check_errors.sh
# Without NVGT set, only the Python runner is used.
fail=0
for f in tests/errors/*.talk; do
  out=$(python3 easy_talker.py --check "$f" 2>&1 | head -1)
  case "$out" in
    "I found"*) ;;
    *) echo "PYTHON FAIL $f: expected a mistake, got: $out"; fail=1 ;;
  esac
  if [ -n "$NVGT" ]; then
    log=$(mktemp)
    "$NVGT" easy_talker.nvgt -- "$PWD/$f" --check --log "$log" >/dev/null 2>&1
    out=$(head -1 "$log")
    rm -f "$log"
    case "$out" in
      "I found"*) ;;
      *) echo "NVGT FAIL $f: expected a mistake, got: $out"; fail=1 ;;
    esac
  fi
done
if [ "$fail" = 0 ]; then echo "All broken scripts are caught on all runners."; fi
exit $fail
