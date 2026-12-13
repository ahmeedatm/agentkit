#!/usr/bin/env python3
"""PreToolUse (Edit, MultiEdit, Write) : Claude n'affaiblit pas un test pour passer au vert.

Dans tout dépôt, une édition d'un fichier de test est refusée si elle retire des assertions
ou ajoute un skip (lignes de commentaire ignorées). Changer une valeur attendue, ajouter des
tests ou créer un fichier passe. Pour un changement voulu (test obsolète, demande de l'utilisateur),
déclarer le chemin relatif dans `<racine git>/.claude/test-weaken-ok`, distinct du
`test-scope` du garde pro. C'est un signal, pas une frontière : Bash le contourne.
"""
import json
import os
import re
import sys

EXEMPTION = os.path.join(".claude", "test-weaken-ok")
FICHIER_TEST = re.compile(
    r"(^|/)(test_[^/]+\.py|[^/]+_test\.(py|go)|[^/]+\.(test|spec)\.[cm]?[jt]sx?"
    r"|[^/]+\.robot|[^/]+\.bats|[^/]+Test\.(java|kt|swift))$"
    r"|/(tests?|__tests__|spec)/[^/]+\.(py|[cm]?[jt]sx?|go|rb|sh)$"
)
COMMENTAIRE = re.compile(r"^\s*(#|//|/?\*)")
ASSERTION = re.compile(r"\bassert\w*|\bexpect\s*\(|\.should\b|\bt\.(Error|Fatal)\w*\(|\bXCTAssert\w*")
SKIP = re.compile(
    r"pytest\.mark\.(skip|xfail)|unittest\.skip|\b(it|test|describe)\.(skip|only|todo)\b"
    r"|\bx(it|describe|test)\s*\(|\bt\.Skip\w*\("
)
PROPRES = {  # motifs valables seulement pour une extension
    ".robot": (re.compile(r"^\s+Should\s"), re.compile(r"^\s+Skip\b|\[Tags\].*\bskip\b", re.I)),
    ".bats": (re.compile(r"^\s*\[\[?\s"), re.compile(r"^\s*skip\b")),
}


def unix(chemin):
    return chemin.replace("\\", "/")


def racine_git(chemin):
    dossier = os.path.dirname(os.path.abspath(chemin))
    while dossier != os.path.dirname(dossier):
        if os.path.exists(os.path.join(dossier, ".git")):
            return dossier
        dossier = os.path.dirname(dossier)
    return None


def relatif(chemin):
    racine = racine_git(chemin)
    return unix(os.path.relpath(os.path.abspath(chemin), racine)) if racine else unix(chemin), racine


def declare(chemin):
    rel, racine = relatif(chemin)
    if not racine:
        return False
    try:
        with open(os.path.join(racine, EXEMPTION), encoding="utf-8") as f:
            return rel in {unix(l.strip()) for l in f if l.strip() and not l.startswith("#")}
    except OSError:
        return False


def compter(texte, ext):
    assertion, skip = PROPRES.get(ext, (None, None))
    a = s = 0
    for ligne in texte.splitlines():
        if COMMENTAIRE.match(ligne):
            continue
        a += len(ASSERTION.findall(ligne)) + bool(assertion and assertion.search(ligne))
        s += len(SKIP.findall(ligne)) + bool(skip and skip.search(ligne))
    return a, s


def affaiblit(avant, apres, ext):
    """Raison du refus, ou None."""
    (a, s), (b, t) = compter(avant, ext), compter(apres, ext)
    if b < a:
        return f"{a - b} assertion(s) retirée(s)"
    if t > s:
        return "skip ajouté"
    return None


def avant_apres(outil, entree, chemin):
    if outil == "Edit":
        return entree.get("old_string") or "", entree.get("new_string") or ""
    if outil == "MultiEdit":
        edits = entree.get("edits") or []
        return ("\n".join(e.get("old_string") or "" for e in edits),
                "\n".join(e.get("new_string") or "" for e in edits))
    if outil == "Write" and os.path.isfile(chemin):
        try:
            with open(chemin, encoding="utf-8") as f:
                return f.read(), entree.get("content") or ""
        except (OSError, UnicodeDecodeError):
            return None
    return None


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    outil = data.get("tool_name")
    entree = data.get("tool_input") or {}
    chemin = entree.get("file_path") or ""
    if outil not in ("Edit", "MultiEdit", "Write") or not FICHIER_TEST.search(unix(chemin)):
        return
    paire = avant_apres(outil, entree, chemin)
    raison = paire and affaiblit(*paire, os.path.splitext(unix(chemin))[1])
    if not raison or declare(chemin):
        return
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": (
            f"Test affaibli ({raison}) : {relatif(chemin)[0]}. On ne retire pas une assertion et "
            "on n'ajoute pas de skip pour passer au vert : corrige le code. Si le changement est "
            "voulu (test obsolète, demande de l'utilisateur), ajoute ce chemin dans "
            f"`<racine git>/{unix(EXEMPTION)}`, dis-le dans ta réponse et montre le diff du test."
        ),
    }}))


if __name__ == "__main__":
    main()
