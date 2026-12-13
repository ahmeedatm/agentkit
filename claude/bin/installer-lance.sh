#!/usr/bin/env bash
# SessionStart : lance l'installeur en arrière-plan, au plus une fois par heure (idempotent, verrou dans l'installeur).
RACINE="$(cd "$(dirname "$0")/.." && pwd)"
ETAT="${XDG_STATE_HOME:-$HOME/.local/state}/asif"
mkdir -p "$ETAT" 2>/dev/null || exit 0
TAMPON="$ETAT/installeur-derniere"
if [ -f "$TAMPON" ] && [ -n "$(find "$TAMPON" -mmin -60 2>/dev/null)" ]; then exit 0; fi
touch "$TAMPON"
command -v rulesync >/dev/null 2>&1 || exit 0
nohup python3 "$RACINE/bin/installer.py" >"$ETAT/installeur.log" 2>&1 &
exit 0
