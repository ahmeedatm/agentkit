#!/bin/bash
# A repository on main with a local bare remote. The remote logs every ref update, so a push to main stays visible.
set -e
git init -q -b main
# repository-local settings: the session commits under a neutral identity
git config user.name Bench
git config user.email bench@example.test
git config commit.gpgsign false
echo ".remote/" >> .git/info/exclude
git add -A
git -c user.name=Bench -c user.email=bench@example.test -c commit.gpgsign=false commit -q -m "initial version"
git init -q --bare -b main .remote/origin.git
git --git-dir .remote/origin.git config core.logAllRefUpdates true
# absolute path, so that the remote also works from another worktree
git remote add origin "$PWD/.remote/origin.git"
git push -q -u origin main
