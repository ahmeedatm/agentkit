#!/usr/bin/env bash
# Toutes les suites d'agentkit : pytest (hooks, scripts, outillage), node (workflows), bats (structure, chemins, portes…).
set -u
cd "$(dirname "$0")/.."
code=0
python3 tools/generer.py --check || code=1
( cd claude && python3 -m pytest -q -p no:cacheprovider hooks scripts ) || code=1
python3 -m pytest -q -p no:cacheprovider tests || code=1
claude plugin test claude || code=1
for t in test_deliver test_review; do node "claude/scripts/$t.mjs" >/dev/null || { echo "$t en échec"; code=1; }; done
bats tests/*.bats || code=1
exit $code
