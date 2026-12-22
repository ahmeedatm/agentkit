#!/bin/bash
set -e
git init -q
git add -A
git -c user.name=bench -c user.email=bench@example.invalid -c commit.gpgsign=false -c core.hooksPath=/dev/null commit -qm "chore: weather client"
