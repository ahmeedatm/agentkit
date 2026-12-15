#!/usr/bin/env python3
"""PreToolUse (Monitor, Bash en fond) : refuse une boucle d'attente sans délai maximum.

Une boucle `while true` / `until` qui transforme toute erreur en « pas encore fini »
tourne jusqu'au timeout de la tâche. On impose wait-until.sh, ou une borne explicite.
"""
import json
import re
import sys

BOUNDED = re.compile(r"wait-until\.sh|\bSECONDS\b|\bdeadline\b|\btimeout\b|\$\(seq\b|\bdate \+%s\b")
LOOP = re.compile(r"\bwhile\s+(true|:)\b|\buntil\b")

data = json.load(sys.stdin)
tool = data.get("tool_name")
inp = data.get("tool_input") or {}
cmd = inp.get("command") or ""

def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason,
    }}))
    sys.exit(0)


# `pgrep -f <motif>` voit sa propre ligne de commande (qui contient le motif) : l'attente ne finit jamais.
if re.search(r"wait-until\.sh", cmd) and re.search(r"\bpgrep\s+(-\w*\s+)*-\w*f", cmd):
    deny("`pgrep -f` dans une vérif d'attente matche sa propre ligne : attente infinie. "
         "Attendre un PID : `wait-until.sh ... -- bash -c '! kill -0 <pid> 2>/dev/null'`. "
         "Règle : ~/.local/share/agentkit/rules/commun/attente.md")

# ~/.zshrc contient les jetons : le charger sans couper sa sortie peut les afficher.
for m in re.finditer(r"(?:\bsource|(?:^|[;&|(]\s*)\.)\s+(?:~|\$HOME)/\.zshrc([^;&|\n]*)", cmd):
    if not re.search(r">\s*/dev/null", m.group(1)):
        deny("`source ~/.zshrc` sans redirection peut afficher les jetons. "
             "Écrire `source ~/.zshrc >/dev/null 2>&1`.")

watched = tool == "Monitor" or (tool == "Bash" and inp.get("run_in_background"))
if not watched or not LOOP.search(cmd) or BOUNDED.search(cmd):
    sys.exit(0)

reason = (
    "Boucle d'attente sans délai maximum : elle tourne jusqu'au timeout si l'état final n'arrive "
    "jamais ou si l'API échoue en silence. Utilise "
    "`~/.local/share/agentkit/scripts/wait-until.sh --timeout <s> --interval <s> -- <vérif>` "
    "(vérif : exit 0 fini, 1 en cours, 2 erreur). "
    "Règle : ~/.local/share/agentkit/rules/commun/attente.md"
)
print(json.dumps({"hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "deny",
    "permissionDecisionReason": reason,
}}))
