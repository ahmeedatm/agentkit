#!/usr/bin/env bash
# Revue du journal de frictions des skills : propose, ne modifie aucune règle.
#
#   revue-journal.sh
#
# Journal : ${XDG_STATE_HOME:-~/.local/state}/agentkit/journal-skills.md
# Sans ligne nouvelle depuis la dernière revue -> sortie 0, claude non appelé.
# Sinon : `claude -p` (skill learn, portée JOURNAL) écrit le rapport dans
# ${XDG_STATE_HOME}/agentkit/revues/AAAA-MM-JJ.md, puis le journal est marqué relu
# (nombre de lignes dans journal-skills.relu). Échec de claude -> journal non marqué, sortie 1.

set -u
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"

base="${XDG_STATE_HOME:-$HOME/.local/state}/agentkit"
journal="$base/journal-skills.md"
marque="$base/journal-skills.relu"

[ -f "$journal" ] || exit 0
total=$(wc -l < "$journal" | tr -d ' ')
relu=0
[ -f "$marque" ] && relu=$(tr -d ' \n' < "$marque")
case "$relu" in ''|*[!0-9]*) relu=0 ;; esac
[ "$total" -gt "$relu" ] || exit 0

mkdir -p "$base/revues"
rapport="$base/revues/$(date +%Y-%m-%d).md"
tmp="$rapport.tmp.$$"
trap 'rm -f "$tmp"' EXIT

consigne="Applique la skill agentkit:learn, portée JOURNAL, au fichier $journal (lignes $((relu + 1)) à $total). \
Propose seulement : réponds par un rapport Markdown, ne modifie aucune règle, aucun fichier."

# Non interactif : lecture seule, et accès au dossier du journal (hors du dossier courant).
if ! claude -p "$consigne" --add-dir "$base" --allowedTools Read Grep Glob Skill > "$tmp" || [ ! -s "$tmp" ]; then
  echo "revue-journal.sh : claude a échoué ou n'a rien rendu, journal non marqué relu" >&2
  exit 1
fi
cat "$tmp" >> "$rapport"
echo "$total" > "$marque"
echo "Rapport : $rapport ($((total - relu)) lignes relues)"
