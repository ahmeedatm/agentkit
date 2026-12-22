#!/usr/bin/env bash
# SessionStart: sets up the stable link, then starts the installer in the background, at most once an hour (idempotent,
# lock inside the installer). AGENTKIT_SANDBOX=1 (benchmarks): touch nothing outside the workspace.
[ "${AGENTKIT_SANDBOX:-}" != 1 ] || exit 0
ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
# ~/.local/share/agentkit -> root of this plugin, at every session: the installer sets it up too, but it is skipped without
# rulesync. A real folder at that place is never touched.
STABLE="$HOME/.local/share/agentkit"
if [ -L "$STABLE" ] || [ ! -e "$STABLE" ]; then
  if [ "$(readlink "$STABLE" 2>/dev/null)" != "$ROOT" ]; then
    mkdir -p "$HOME/.local/share" && ln -sfn "$ROOT" "$STABLE"
  fi
fi
STATE_BASE="${XDG_STATE_HOME:-$HOME/.local/state}"
STATE="$STATE_BASE/agentkit"
mkdir -p "$STATE" 2>/dev/null || exit 0
# Grok has no injection at startup: its optional index is a file of ~/.grok/rules/, rewritten at every session (fast
# pass, without rulesync or stamp) so as not to wait for the hourly full pass.
if [ -d "$HOME/.grok/rules" ]; then
  nohup python3 "$ROOT/bin/installer.py" --index-grok >"$STATE/installer-grok-index.log" 2>&1 &
fi
STAMP="$STATE/installer-last"
if [ -f "$STAMP" ] && [ -n "$(find "$STAMP" -mmin -60 2>/dev/null)" ]; then exit 0; fi
touch "$STAMP"
if ! command -v rulesync >/dev/null 2>&1; then
  # Without rulesync, agy and OpenCode are skipped; Grok and pi do not need it.
  TARGETS=""
  if [ -d "$HOME/.grok" ] || command -v grok >/dev/null 2>&1; then TARGETS="grok"; fi
  if [ -d "$HOME/.pi/agent" ]; then TARGETS="${TARGETS:+$TARGETS,}pi"; fi
  if [ -n "$TARGETS" ]; then
    nohup python3 "$ROOT/bin/installer.py" --targets "$TARGETS" >"$STATE/installer.log" 2>&1 &
  fi
  exit 0
fi
nohup python3 "$ROOT/bin/installer.py" >"$STATE/installer.log" 2>&1 &
exit 0
