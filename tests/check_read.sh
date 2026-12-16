#!/bin/sh
# Reads every example aloud with both runners (--read) and checks that the
# two descriptions match word for word, so the runners can never drift apart.
# This is the guard for the rule that a language change lands in both
# runners in the same commit.
# Usage from the repo folder:  NVGT=/path/to/nvgt sh tests/check_read.sh
# It needs both runners. If either is missing it says so and exits 2, so it
# can never pass without having compared anything.
if [ -z "$NVGT" ]; then
  echo "check_read needs both runners, and NVGT is not set." >&2
  echo "Run it as: NVGT=/path/to/nvgt sh tests/check_read.sh" >&2
  exit 2
fi
if ! command -v python3 >/dev/null 2>&1; then
  echo "check_read needs both runners, and python3 is not installed." >&2
  exit 2
fi
fail=0
for f in examples/*.talk examples/tiny/*.talk; do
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
[ "$fail" = 0 ] && echo "All examples read the same on both runners."
exit $fail
