#!/usr/bin/env bash
# Installe agentkit pour les CLI autres que Claude Code (agy, OpenCode, Codex) et pose le chemin stable ~/.local/share/agentkit.
# Claude Code : /plugin marketplace add ahmeedatm/agentkit puis /plugin install agentkit@agentkit (mise à jour auto : voir README).
# Usage : ./install.sh [--dry-run]        Python 3.9+, rulesync (brew install rulesync) requis.
set -euo pipefail
ICI="$(cd "$(dirname "$0")" && pwd)"
git -C "$ICI" config core.hooksPath .githooks 2>/dev/null || true
command -v rulesync >/dev/null || { echo "rulesync introuvable : brew tap dyoshikawa/rulesync https://github.com/dyoshikawa/rulesync && brew install rulesync" >&2; exit 1; }
exec python3 "$ICI/claude/bin/installer.py" "$@"
