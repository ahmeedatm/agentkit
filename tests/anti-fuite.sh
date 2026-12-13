#!/usr/bin/env bash
# Refuse tout détail personnel (vault, machines, IP, employeur) dans le dépôt public. Code 0 = propre.
set -u
cd "$(git rev-parse --show-toplevel)"
allow=$(grep -v '^#' tests/anti-fuite.allow | cut -f1 | grep -v '^$' | paste -sd'|' -)
# motifs.local (non commité) : les détails propres à la machine de l'auteur, qu'on ne publie pas non plus
motifs=tests/anti-fuite.motifs
if [ -f tests/anti-fuite.motifs.local ]; then motifs=$(mktemp); cat tests/anti-fuite.motifs tests/anti-fuite.motifs.local > "$motifs"; fi
fuites=$(git grep -IEn -f "$motifs" -- . ':!.gitleaks.toml' |
  awk -F: -v re="$allow" '$1 !~ re {print}')
if [ -n "$fuites" ]; then echo "$fuites" | cut -c1-200; echo "anti-fuite : $(echo "$fuites" | wc -l | tr -d ' ') ligne(s) perso" >&2; exit 1; fi
echo "anti-fuite : propre"
