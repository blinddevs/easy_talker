#!/bin/sh
# Reads every example aloud with both runners (--read) and checks the
# two descriptions match word for word, so the runners never drift.
# Usage from the repo folder:  NVGT=/path/to/nvgt sh tests/check_read.sh
# Without NVGT set there is nothing to compare, so it does nothing.
[ -z "$NVGT" ] && exit 0
fail=0
for f in examples/*.talk; do
  b=$(basename "$f" .talk)
  py=$(mktemp); nv=$(mktemp)
  python3 easy_talker.py --read "$f" > "$py" 2>&1
  "$NVGT" easy_talker.nvgt -- "$f" --read --log "$nv" >/dev/null 2>&1
  sed -i 's/\r$//' "$nv"
  if ! diff -q "$py" "$nv" >/dev/null; then
    echo "READ DIFF $f:"
    diff "$py" "$nv" | head -10
    fail=1
  fi
  rm -f "$py" "$nv"
done
if [ "$fail" = 0 ]; then echo "All examples read the same on all runners."; fi
exit $fail
