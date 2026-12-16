#!/bin/sh
# Checks that broken scripts get friendly errors from every runner that is
# installed.
# Usage from the repo folder:
#   sh tests/check_errors.sh                      Python only
#   NVGT=/path/to/nvgt sh tests/check_errors.sh   both runners
fail=0
ran=0
if command -v python3 >/dev/null 2>&1; then
  ran=1
  for f in tests/errors/*.talk; do
    out=$(python3 easy_talker.py --check "$f" 2>&1 | head -1)
    case "$out" in
      "I found"*) ;;
      *) echo "PYTHON FAIL $f: expected a mistake, got: ${out:-no output}"; fail=1 ;;
    esac
  done
else
  echo "No python3 here, so the Python runner was not checked."
fi
if [ -n "$NVGT" ]; then
  ran=1
  for f in tests/errors/*.talk; do
    log=$(mktemp)
    "$NVGT" easy_talker.nvgt -- "$PWD/$f" --check --log "$log" >/dev/null 2>&1
    out=$(head -1 "$log")
    rm -f "$log"
    case "$out" in
      "I found"*) ;;
      *) echo "NVGT FAIL $f: expected a mistake, got: ${out:-no log written}"; fail=1 ;;
    esac
  done
fi
if [ "$ran" = 0 ]; then
  echo "No runner to check with: install python3 or set NVGT=/path/to/nvgt." >&2
  exit 2
fi
[ "$fail" = 0 ] && echo "All broken scripts are caught on all runners that are installed."
exit $fail
