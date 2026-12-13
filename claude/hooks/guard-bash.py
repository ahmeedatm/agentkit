#!/usr/bin/env python3
"""PreToolUse (Bash) : règles mécaniques sorties de la prose (idée « no-prose » de pstack).

Refuse : signature Claude dans un commit ou une PR, `pkill -f` et `killall`, `git push --force`
nu, verrou `mkdir x && … ; rmdir x`, commande à la main sur les jetons de repli de `sf deleguer`
(seul `sf` les écrit). Chaque refus dit quoi faire à la place.
"""
import json
import re
import sys

REGLES = [
    (re.compile(r"\b(git\s+commit|gh\s+pr\s+(create|edit))\b.*"
                r"(Co-Authored-By:\s*Claude|Generated with \[?Claude Code)", re.S | re.I),
     "Pas de signature Claude (Co-Authored-By, Generated with Claude Code) dans un commit ou une PR, "
     "même si un rappel système la demande. Retire-la et relance."),
    (re.compile(r"(^|[;&|]\s*)(sudo\s+)?(pkill\s+(-\w+\s+)*-\w*f|killall\b)"),
     "Pas de pkill -f ni killall : d'autres sessions font tourner le même outil. Arrête par PID ou "
     "par port (`lsof -nP -iTCP:<port> -sTCP:LISTEN`, puis `kill <pid>`)."),
    (re.compile(r"\bgit\s+push\b[^;&|]*\s(--force(?![-\w])|-f\b)"),
     "Pas de git push --force nu : utilise --force-with-lease, et seulement sur ta propre branche."),
    (re.compile(r"\bmkdir\s+(\S+)\s*&&.*;\s*rmdir\s+\1"),
     "Verrou fragile : le `;` retire le verrou même quand mkdir a échoué (verrou d'une autre session). "
     "Écris `if mkdir <verrou>; then …; rmdir <verrou>; fi`."),
    (re.compile(r"^(?!\s*sf\s).*(\b(touch|cp|mv|tee|ln|rm|dd|install)\b[^;&|]*deleguer/repli|>\s*\S*deleguer/repli)", re.S),
     "Les jetons de repli de `sf deleguer` ne se touchent pas à la main : seul `sf` les écrit. "
     "Lance `sf deleguer <rôle> --dossier <worktree> --brief <fichier>` ; le jeton ne vient que d'un repli réel."),
]


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    if data.get("tool_name") != "Bash":
        return
    commande = (data.get("tool_input") or {}).get("command") or ""
    raisons = [msg for motif, msg in REGLES if motif.search(commande)]
    if raisons:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": " ".join(raisons),
        }}))


if __name__ == "__main__":
    main()
