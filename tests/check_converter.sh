#!/bin/sh
# Converts the samples in tests/converter and runs easy talker's own checker
# on the result. A converter that writes something the language will not run
# is worse than no converter, so the output has to pass the checker.
# Usage from the repo folder:  sh tests/check_converter.sh
fail=0
ran=0
for f in tests/converter/sample.nvgt tests/converter/sample.py; do
  [ -f "$f" ] || continue
  ran=1
  out=$(mktemp "${TMPDIR:-/tmp}/converted.XXXXXX").talk
  python3 tools/to_easy_talker.py "$f" -o "$out" --no-say >/dev/null 2>&1
  if [ ! -s "$out" ]; then echo "FAIL $f: nothing was written"; fail=1; rm -f "$out"; continue; fi
  checked=$(python3 easy_talker.py --check "$out" 2>&1 | head -1)
  case "$checked" in
    "All good"*) ;;
    *) echo "FAIL $f: easy talker would not run the result: $checked"; fail=1 ;;
  esac
  rm -f "$out"
done
if [ "$ran" = "0" ]; then echo "No samples to convert."; exit 1; fi
[ "$fail" = "0" ] && echo "The converter's output passes easy talker's checker."
exit "$fail"
