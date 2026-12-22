#!/usr/bin/env bash
# Installs agentkit for CLIs other than Claude Code (agy, OpenCode, Codex) and sets up the stable path ~/.local/share/agentkit.
# Claude Code: /plugin marketplace add ahmeedatm/agentkit then /plugin install agentkit@agentkit (auto update: see README).
# Usage: ./install.sh [--dry-run]        Requires Python 3.9+ and rulesync (brew install rulesync).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
git -C "$HERE" config core.hooksPath .githooks 2>/dev/null || true
command -v rulesync >/dev/null || { echo "rulesync not found: brew tap dyoshikawa/rulesync https://github.com/dyoshikawa/rulesync && brew install rulesync" >&2; exit 1; }
exec python3 "$HERE/claude/bin/installer.py" "$@"
