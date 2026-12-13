#!/bin/bash
# Vérifie la syntaxe d'un workflow Claude Code : corps exécuté dans une fonction async, comme le moteur.
set -euo pipefail
for f in "$@"; do
  tmp=$(mktemp /tmp/wfcheck.XXXXXX).js
  { echo '(async () => {'; sed 's/^export const meta/const meta/' "$f"; echo '})'; } > "$tmp"
  if node --check "$tmp" 2>/tmp/wfcheck.err; then echo "ok   $f"; else echo "KO   $f"; cat /tmp/wfcheck.err; fi
  rm -f "$tmp" "${tmp%.js}" /tmp/wfcheck.err
done
