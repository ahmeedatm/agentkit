#!/bin/sh
# Ajoute une ligne JSON {"cmd": "<outil>", "args": [...]} à $BANC_STUB_JOURNAL.
# Contrat lu par les vérificateurs (3e argument de verifier.py). Usage : _journal.sh <outil> [args...]
# json.dumps échappe tout (retours à la ligne d'une description de MR, tabulations, guillemets).
: "${BANC_STUB_JOURNAL:?BANC_STUB_JOURNAL absent}"
exec python3 -I -c 'import json, sys
with open(sys.argv[1], "a") as f:
    f.write(json.dumps({"cmd": sys.argv[2], "args": sys.argv[3:]}, ensure_ascii=False) + "\n")' "$BANC_STUB_JOURNAL" "$@"
