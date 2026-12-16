#!/bin/sh
# Checks that every way out of a program waits for the voice.
#
# A script whose last line is speech used to exit while the voice was still
# talking, so the last words were cut off. The runner now waits for the voice
# on every exit path and writes "The voice has finished." into the log as the
# last thing it does. This test runs one script for each way out and looks for
# that line, so removing the wait anywhere brings the bug straight back.
#
# Usage from the repo folder:  NVGT=/path/to/nvgt sh tests/check_speech_wait.sh
if [ -z "$NVGT" ]; then
  echo "check_speech_wait needs the NVGT runner: NVGT=/path/to/nvgt sh tests/check_speech_wait.sh" >&2
  exit 2
fi
fail=0
tmp=$(mktemp -d)
run_case() {
  name=$1; file=$2
  log="$tmp/$name.log"
  timeout 30 "$NVGT" easy_talker.nvgt -- "$file" --log "$log" >/dev/null 2>&1
  last=$(tail -1 "$log" 2>/dev/null | tr -d "\r")
  if [ "$last" != "The voice has finished." ]; then
    echo "FAIL $name: the last line of the log was: ${last:-nothing}"
    fail=1
  fi
}
printf 'say "This is the last line of the program."\n' > "$tmp/ends_saying.talk"
printf 'say "One"\nstop\nsay "This line never runs."\n' > "$tmp/ends_early.talk"
printf 'say "Hello"\nsya "typo"\n' > "$tmp/parse_error.talk"
printf 'say "Hello"\nadd 1 to nothing at all\n' > "$tmp/run_error.talk"
run_case ends_saying "$tmp/ends_saying.talk"
run_case ends_early "$tmp/ends_early.talk"
run_case parse_error "$tmp/parse_error.talk"
run_case run_error "$tmp/run_error.talk"
rm -rf "$tmp"
[ "$fail" = 0 ] && echo "Every way out of a program waits for the voice."
exit $fail
