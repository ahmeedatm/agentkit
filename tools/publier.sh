#!/usr/bin/env bash
# Prépare le dépôt à publier : une branche `main` à premier commit unique (historique non publiable : voir DECISIONS.md).
# Ne pousse rien. Usage : tools/publier.sh   puis, à la main : git remote add origin <url> && git push -u origin main
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
[ -z "$(git status --porcelain)" ] || { echo "arbre non propre : commite d'abord" >&2; exit 1; }
python3 tools/generer.py --check
bash tests/anti-fuite.sh
gitleaks dir --config .gitleaks.toml --redact --no-banner .
git checkout --orphan main-publication
git add -A
git commit -qm "agentkit : première publication (méthode de travail pour agents de code)"
git branch -M main-publication main 2>/dev/null || git branch -M main
echo "branche main prête (1 commit). L'historique complet reste dans la branche integration."
