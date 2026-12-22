#!/usr/bin/env bash
# All agentkit suites: pytest (hooks, scripts, tooling), node (workflows), bats (structure, paths, routes…).
set -u
cd "$(dirname "$0")/.."
code=0
python3 tools/generate.py --check || code=1
( cd claude && python3 -m pytest -q -p no:cacheprovider hooks scripts ) || code=1
python3 -m pytest -q -p no:cacheprovider tests || code=1
claude plugin test claude || code=1
for t in test_deliver test_review; do node "claude/scripts/$t.mjs" >/dev/null || { echo "$t failed"; code=1; }; done
bash tests/pi.sh || code=1
bash tests/neutral-text.sh || code=1
bats tests/*.bats || code=1
exit $code
