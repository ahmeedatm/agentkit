#!/usr/bin/env bash
# Waits for a check command to succeed, with a maximum delay.
#
#   wait-until.sh [--timeout 1800] [--interval 30] [--max-errors 3] -- <command>
#
# The check command decides the state through its exit code:
#   0  done          -> print its output and exit 0
#   1  not yet       -> wait --interval then try again
#   2+ error         -> after --max-errors errors in a row, exit 2 with the error
# Delay exceeded -> exit 124 with the last output seen.
# Every change of output is printed (useful under Monitor: one event per change).

set -u
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

timeout=1800 interval=30 max_errors=3
while [ $# -gt 0 ]; do
  case "$1" in
    --timeout) timeout=$2; shift 2 ;;
    --interval) interval=$2; shift 2 ;;
    --max-errors) max_errors=$2; shift 2 ;;
    --) shift; break ;;
    *) break ;;
  esac
done
[ $# -gt 0 ] || { echo "usage: wait-until.sh [--timeout s] [--interval s] [--max-errors n] -- <command>" >&2; exit 64; }

deadline=$((SECONDS + timeout)) errors=0 prev=""
while :; do
  out=$("$@" 2>&1); rc=$?
  if [ "$out" != "$prev" ] && [ -n "$out" ]; then echo "$out"; prev=$out; fi
  case $rc in
    0) exit 0 ;;
    1) errors=0 ;;
    *) errors=$((errors + 1))
       if [ "$errors" -ge "$max_errors" ]; then
         echo "ERROR: the check failed $errors times in a row (code $rc): $out" >&2
         exit 2
       fi ;;
  esac
  if [ "$SECONDS" -ge "$deadline" ]; then
    echo "TIMEOUT after ${timeout}s, last state: ${out:-empty}" >&2
    exit 124
  fi
  sleep "$interval"
done
