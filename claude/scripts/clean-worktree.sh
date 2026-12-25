#!/bin/sh
# Cleans up the worktree the session runs in, deferred: the removal closes the agent's tab under Orca,
# so it must happen after its report. The `jev branch` hook refuses immediate removal.
# Only when the user has said it is fine: a session never cleans up its worktree on its own
# (git-workflow.md). Run at the end of a task, it killed a session the user was still talking to (2026-12-10).
# Usage: clean-worktree.sh <worktree path>   (CLEAN_TIMEOUT=seconds, 120 by default)
# Dirty tree or unmerged branch: nothing is lost, the script refuses or keeps the branch.
set -eu

[ $# -eq 1 ] || { echo "usage: $0 <worktree path>" >&2; exit 2; }
# T3 cleans up its own worktrees: nothing is deleted under them, even one already removed
t3_root=$(cd "$HOME/.t3/worktrees" 2>/dev/null && pwd -P) || t3_root="$HOME/.t3/worktrees"
path=$(cd "$1" 2>/dev/null && pwd -P) || path=$1
case "$path" in
  "$t3_root"/*|"$HOME"/.t3/worktrees/*) echo "T3 manages its worktrees: nothing is deleted ($path)"; exit 0 ;;
esac
path=$(cd "$1" && pwd -P)
timeout=${CLEAN_TIMEOUT:-120}
journal=/tmp/clean-worktree.log

common=$(git -C "$path" rev-parse --path-format=absolute --git-common-dir)
repo=$(dirname "$common")
[ "$repo" != "$path" ] || { echo "FAILED: $path is the main repository, not a worktree." >&2; exit 1; }
if [ -n "$(git -C "$path" status --porcelain)" ]; then
  echo "FAILED: $path has uncommitted changes, nothing is cleaned up." >&2
  git -C "$path" status -s >&2
  exit 1
fi
branch=$(git -C "$path" symbolic-ref --quiet --short HEAD || true)

# perl setsid: the cleanup leaves the session's process group, it survives if Orca or Claude Code kills it
nohup perl -MPOSIX=setsid -e 'setsid; exec @ARGV' sh -c '
  sleep "$1"; path=$2; repo=$3; branch=$4
  echo "$(date "+%F %T") cleaning up $path"
  if [ -n "$(git -C "$path" status --porcelain)" ]; then
    echo "FAILED: $path changed since, nothing is cleaned up"; git -C "$path" status -s; exit 1
  fi
  if [ -n "${ORCA_CLI_COMMAND:-}" ]; then
    (cd "$repo" && "$ORCA_CLI_COMMAND" worktree rm --worktree "path:$path" --delete-branch --json)
  else
    git -C "$repo" worktree remove "$path"
    if [ -n "$branch" ] && git -C "$repo" merge-base --is-ancestor "$branch" origin/HEAD; then
      git -C "$repo" branch -D "$branch"
    elif [ -n "$branch" ]; then
      echo "branch $branch kept: not merged into origin/HEAD"
    fi
  fi
  git -C "$repo" fetch -q --prune
' _ "$timeout" "$path" "$repo" "$branch" >>"$journal" 2>&1 &

echo "DONE: $path will be cleaned up in $timeout s (log: $journal). Give your report now."
