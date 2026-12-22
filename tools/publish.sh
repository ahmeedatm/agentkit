#!/usr/bin/env bash
# Prepares the repository for publication: a `main` branch with a single first commit (history not publishable: see DECISIONS.md).
# Pushes nothing. Usage: tools/publish.sh   then, by hand: git remote add origin <url> && git push -u origin main
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
[ -z "$(git status --porcelain)" ] || { echo "dirty tree: commit first" >&2; exit 1; }
python3 tools/generate.py --check
bash tests/leak-check.sh
gitleaks dir --config .gitleaks.toml --redact --no-banner .
git checkout --orphan main-publication
git add -A
git commit -qm "agentkit: first publication (working method for coding agents)"
git branch -M main-publication main 2>/dev/null || git branch -M main
echo "main branch ready (1 commit). The full history stays in the integration branch."
