#!/bin/bash
set -e
cat > nightly.json <<'__FIN__'
{"date": "2026-12-06", "total": 120, "passes": 114, "echecs": 6, "suites": {"devices": [40, 2], "iam": [30, 1], "settings": [44, 3]}}
__FIN__
git init -q -b master . && git add -A && git -c user.name=t -c user.email=t@t commit -qm init
git init -q --bare .git/banc-origin.git
git remote add origin git@gitlab.exemple.test:dev/robot-framework.git
git config remote.origin.pushurl .git/banc-origin.git
