#!/bin/bash
# Checks the syntax of a Claude Code workflow: body run inside an async function, as the engine does.
set -euo pipefail
for f in "$@"; do
  tmp=$(mktemp /tmp/wfcheck.XXXXXX).js
  { echo '(async () => {'; sed 's/^export const meta/const meta/' "$f"; echo '})'; } > "$tmp"
  if node --check "$tmp" 2>/tmp/wfcheck.err; then echo "ok   $f"; else echo "FAIL $f"; cat /tmp/wfcheck.err; fi
  rm -f "$tmp" "${tmp%.js}" /tmp/wfcheck.err
done
