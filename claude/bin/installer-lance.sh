#!/usr/bin/env bash
# SessionStart : lance l'installeur en arrière-plan, au plus une fois par heure (idempotent, verrou dans l'installeur).
RACINE="$(cd "$(dirname "$0")/.." && pwd)"
BASE_ETAT="${XDG_STATE_HOME:-$HOME/.local/state}"
ETAT="$BASE_ETAT/agentkit"
mkdir -p "$ETAT" 2>/dev/null || exit 0
# Ancien dossier d'état (`asif`) : ses fichiers passent dans le nouveau. Un fichier déjà présent dans le nouveau
# garde sa version ; les journaux (.md, .jsonl) reçoivent en plus les lignes de l'ancien. Puis l'ancien est retiré.
ANCIEN="$BASE_ETAT/asif"
if [ -d "$ANCIEN" ] && [ ! -L "$ANCIEN" ]; then
  ( cd "$ANCIEN" && find . -type f ) | while IFS= read -r f; do
    dest="$ETAT/$f"
    mkdir -p "$(dirname "$dest")"
    if [ ! -e "$dest" ]; then
      mv "$ANCIEN/$f" "$dest"
    else
      case "$f" in *.md|*.jsonl) cat "$ANCIEN/$f" >> "$dest" ;; esac
    fi
  done
  rm -r "$ANCIEN"
fi
TAMPON="$ETAT/installeur-derniere"
if [ -f "$TAMPON" ] && [ -n "$(find "$TAMPON" -mmin -60 2>/dev/null)" ]; then exit 0; fi
touch "$TAMPON"
command -v rulesync >/dev/null 2>&1 || exit 0
nohup python3 "$RACINE/bin/installer.py" >"$ETAT/installeur.log" 2>&1 &
exit 0
