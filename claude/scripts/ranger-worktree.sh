#!/bin/sh
# Range le worktree où tourne la session, en différé : la suppression ferme l'onglet de l'agent sous Orca,
# elle doit donc partir après son compte-rendu. Le crochet `jev branche` refuse la suppression immédiate.
# Seulement quand l'utilisateur a dit que c'est bon : une session ne range jamais son worktree d'elle-même
# (git-workflow.md). Lancé en fin de tâche, il a tué une session à qui l'utilisateur parlait encore (2026-12-10).
# Usage : ranger-worktree.sh <chemin du worktree>   (RANGER_DELAI=secondes, 120 par défaut)
# Arbre sale ou branche non intégrée : rien n'est perdu, le script refuse ou garde la branche.
set -eu

[ $# -eq 1 ] || { echo "usage : $0 <chemin du worktree>" >&2; exit 2; }
chemin=$(cd "$1" && pwd -P)
# T3 range lui-même ses worktrees (~/.t3/worktrees) : on ne supprime rien dessous
case "$chemin" in
  "$HOME"/.t3/worktrees/*|"$(cd "$HOME" && pwd -P)"/.t3/worktrees/*)
    echo "T3 gère ses worktrees : $chemin n'est pas rangé ici. Rien n'est supprimé."; exit 0 ;;
esac
delai=${RANGER_DELAI:-120}
journal=/tmp/ranger-worktree.log

commun=$(git -C "$chemin" rev-parse --path-format=absolute --git-common-dir)
depot=$(dirname "$commun")
[ "$depot" != "$chemin" ] || { echo "ÉCHEC : $chemin est le dépôt principal, pas un worktree." >&2; exit 1; }
if [ -n "$(git -C "$chemin" status --porcelain)" ]; then
  echo "ÉCHEC : $chemin a des changements non commités, rien n'est rangé." >&2
  git -C "$chemin" status -s >&2
  exit 1
fi
branche=$(git -C "$chemin" symbolic-ref --quiet --short HEAD || true)

# perl setsid : le rangement quitte le groupe de la session, il survit si Orca ou Claude Code la tue
nohup perl -MPOSIX=setsid -e 'setsid; exec @ARGV' sh -c '
  sleep "$1"; chemin=$2; depot=$3; branche=$4
  echo "$(date "+%F %T") rangement de $chemin"
  if [ -n "$(git -C "$chemin" status --porcelain)" ]; then
    echo "ÉCHEC : $chemin a changé depuis, rien n'"'"'est rangé"; git -C "$chemin" status -s; exit 1
  fi
  if [ -n "${ORCA_CLI_COMMAND:-}" ]; then
    (cd "$depot" && "$ORCA_CLI_COMMAND" worktree rm --worktree "path:$chemin" --delete-branch --json)
  else
    git -C "$depot" worktree remove "$chemin"
    if [ -n "$branche" ] && git -C "$depot" merge-base --is-ancestor "$branche" origin/HEAD; then
      git -C "$depot" branch -D "$branche"
    elif [ -n "$branche" ]; then
      echo "branche $branche gardée : pas intégrée dans origin/HEAD"
    fi
  fi
  git -C "$depot" fetch -q --prune
' _ "$delai" "$chemin" "$depot" "$branche" >>"$journal" 2>&1 &

echo "FINI : $chemin sera rangé dans $delai s (journal : $journal). Rends ton compte-rendu maintenant."
