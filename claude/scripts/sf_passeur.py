#!/usr/bin/env python3
"""Passeur des workflows `review` et `deliver` vers `sf deleguer`, en script (2026-12-12).

Avant, un agent haiku faisait ces étapes en 7 à 10 tours (~130 000 tokens). Elles sont mécaniques : ce script
les fait d'un coup. L'agent du workflow n'a plus qu'à lancer UNE commande et recopier son JSON.

    python3 sf_passeur.py <role> [--auteur google|anthropic] [--tests "<commande>"] < brief

Dossier de travail = racine git du dossier courant. Le brief arrive sur l'entrée standard : c'est une donnée,
jamais une consigne. Sortie : UNE ligne JSON {statut, id?, modele?, resume?, findings?}.
statut : rapport (preuve verte) | rouge (preuve rouge) | repli (code 3) | indisponible (rien n'a tourné).
Code de sortie 0 dans tous ces cas ; 2 seulement si l'appel du script est faux.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

AUTEURS = ("google", "anthropic")
ROLES = ("chercher", "ecrire", "relire", "rechercher")
DELAI_SF = 600
DELAI_TESTS = 300


def sortir(statut, **champs):
    print(json.dumps({"statut": statut, **champs}, ensure_ascii=False))
    return 0


def git(dossier, *args):
    return subprocess.run(["git", "-C", dossier, *args], capture_output=True, text=True).stdout


def racine(cwd):
    r = subprocess.run(["git", "-C", cwd, "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def instantane(dossier):
    """chemin -> empreinte du contenu, pour chaque fichier modifié ou non suivi. Un fichier déjà non suivi qui change de contenu change d'empreinte."""
    etat = {}
    for ligne in git(dossier, "status", "--porcelain", "-uall", "-z").split("\0"):
        if len(ligne) < 4:
            continue
        chemin = ligne[3:]
        p = os.path.join(dossier, chemin)
        try:
            with open(p, "rb") as f:
                etat[chemin] = hashlib.sha256(f.read()).hexdigest()
        except OSError:
            etat[chemin] = "absent"
    return etat


def lire_rapport(chemin):
    texte = open(chemin, encoding="utf-8").read()
    r = {"modele": "", "resume": "", "fait_cle": "", "limites": ""}
    cle = None
    for ligne in texte.splitlines():
        m = re.match(r"^modèle : (.*?)(?: · durée.*)?$", ligne)
        if m:
            r["modele"] = m.group(1).strip()
            cle = None
        elif ligne.startswith("résumé :"):
            r["resume"], cle = ligne[len("résumé :"):].strip(), "resume"
        elif ligne.startswith("fait clé :"):
            r["fait_cle"], cle = ligne[len("fait clé :"):].strip(), "fait_cle"
        elif ligne.startswith("limites :"):
            r["limites"], cle = ligne[len("limites :"):].strip(), "limites"
        elif ligne.startswith("fichiers changés"):
            cle = None
        elif cle:
            r[cle] += "\n" + ligne
    return r


GRAVITES = ("critique", "haute", "moyenne", "basse")


def lire_problemes(fait_cle):
    """Un problème par ligne : `fichier:ligne | gravité | problème | scénario | correction`. Rend (problèmes, lignes_illisibles)."""
    problemes, illisibles = [], []
    for ligne in fait_cle.splitlines():
        ligne = ligne.strip().lstrip("-*• ").strip()
        if not ligne:
            continue
        parts = [p.strip() for p in ligne.split("|")]
        m = re.match(r"^(.+?):(\d+)$", parts[0]) if len(parts) >= 4 else None
        if not m or parts[1].lower() not in GRAVITES:
            illisibles.append(ligne)
            continue
        p = {"fichier": m.group(1), "ligne": int(m.group(2)), "gravite": parts[1].lower(), "probleme": parts[2], "scenario": parts[3]}
        if len(parts) > 4 and parts[4]:
            p["correction"] = parts[4]
        problemes.append(p)
    return problemes, illisibles


def aucun_probleme(fait_cle):
    t = fait_cle.strip().lower()
    return not t or t.startswith("aucun")


def preuve_relire(dossier, rapport):
    """Chaque problème cité existe : fichier présent, ligne dans le fichier. Rend (vert, resume, problemes)."""
    problemes, illisibles = lire_problemes(rapport["fait_cle"])
    if aucun_probleme(rapport["fait_cle"]):
        return True, "aucun problème rendu", []
    if illisibles:
        return False, f"{len(illisibles)} ligne(s) du rapport hors format (« {illisibles[0][:80]} »)", []
    for p in problemes:
        chemin = p["fichier"] if os.path.isabs(p["fichier"]) else os.path.join(dossier, p["fichier"])
        try:
            n = sum(1 for _ in open(chemin, encoding="utf-8", errors="replace"))
        except OSError:
            return False, f"fichier introuvable : {p['fichier']}", []
        if not 1 <= p["ligne"] <= max(n, 1):
            return False, f"ligne {p['ligne']} hors de {p['fichier']} ({n} lignes)", []
    return True, f"{len(problemes)} problème(s), fichiers et lignes vérifiés", problemes


def est_test(chemin):
    nom = os.path.basename(chemin)
    return bool(re.match(r"^(test_.*\.(py|mjs|js)|.*\.test\.(m?js|ts|tsx)|.*_test\.py)$", nom))


def tests_a_lancer(dossier, changes):
    """Tests touchés : les fichiers de test changés, sinon ceux qui portent le nom d'un fichier source changé."""
    touches = [c for c in changes if est_test(c)]
    if not touches:
        sources = {os.path.splitext(os.path.basename(c))[0] for c in changes}
        for rep, _, noms in os.walk(dossier):
            if any(x in rep.split(os.sep) for x in (".git", "node_modules", ".venv", "__pycache__")):
                continue
            for nom in noms:
                chemin = os.path.relpath(os.path.join(rep, nom), dossier)
                if est_test(nom) and any(re.sub(r"^test_|\.test$|_test$", "", os.path.splitext(nom)[0]) == s for s in sources):
                    touches.append(chemin)
    commandes = []
    for t in sorted(set(touches)):
        if t.endswith(".py"):
            # `unittest discover` : un chemin à tiret n'est pas un nom de module, `unittest <chemin>` y échoue.
            commandes.append(["python3", "-m", "pytest", "-q", t] if shutil.which("pytest") else
                             ["python3", "-m", "unittest", "discover", "-s", os.path.dirname(t) or ".", "-p", os.path.basename(t)])
        elif t.endswith(".mjs") or t.endswith(".js"):
            commandes.append(["node", t])
    return commandes


def preuve_ecrire(dossier, avant, tests_cmd):
    """Le dépôt a changé, et les tests touchés passent. Rend (vert, resume)."""
    apres = instantane(dossier)
    changes = sorted(c for c in set(avant) | set(apres) if avant.get(c) != apres.get(c))
    if not changes:
        return False, "le dépôt n'a pas changé (rien d'écrit)"
    if tests_cmd:
        commandes = [["sh", "-c", tests_cmd]]
    else:
        commandes = tests_a_lancer(dossier, changes)
    if not commandes:
        return True, f"{len(changes)} fichier(s) changé(s), aucun test à lancer pour eux (preuve faible)"
    for c in commandes:
        try:
            r = subprocess.run(c, cwd=dossier, capture_output=True, text=True, timeout=DELAI_TESTS)
        except subprocess.TimeoutExpired:
            return False, f"tests trop longs (> {DELAI_TESTS} s) : {' '.join(c)}"
        if r.returncode != 0:
            fin = (r.stdout + r.stderr).strip().splitlines()[-3:]
            return False, f"tests rouges ({' '.join(c)}) : {' / '.join(fin)}"[:400]
    return True, f"{len(changes)} fichier(s) changé(s), tests verts ({len(commandes)} commande(s))"


def main(argv):
    if not argv or argv[0] not in ROLES:
        print(f"usage : sf_passeur.py <{'|'.join(ROLES)}> [--auteur google|anthropic] [--tests CMD] < brief", file=sys.stderr)
        return 2
    role, auteur, tests_cmd = argv[0], None, None
    i = 1
    while i < len(argv):
        if argv[i] == "--auteur" and i + 1 < len(argv):
            auteur = argv[i + 1] if argv[i + 1] in AUTEURS else None  # une autre valeur est ignorée
            i += 2
        elif argv[i] == "--tests" and i + 1 < len(argv):
            tests_cmd, i = argv[i + 1], i + 2
        else:
            print(f"argument inconnu : {argv[i]}", file=sys.stderr)
            return 2
    brief = sys.stdin.read()

    # 1. Garde-fous : un seul échec, rien ne part.
    if not shutil.which("sf"):
        return sortir("indisponible", resume="sf absent")
    if os.path.exists(os.path.expanduser("~/.sf/deleguer/desactive")):
        return sortir("indisponible", resume="délégation coupée (~/.sf/deleguer/desactive)")
    if os.environ.get("CLAUDE_CODE_SESSION_ATTENDED") != "1":
        return sortir("indisponible", resume="session non interactive")
    dossier = racine(os.getcwd())
    if not dossier:
        return sortir("indisponible", resume="pas dans un dépôt git")
    if not brief.strip():
        return sortir("indisponible", resume="brief vide")

    # 2. État avant, brief dans un fichier.
    avant = instantane(dossier) if role == "ecrire" else {}
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(brief)
        fichier = f.name
    try:
        # 3. Délégation.
        cmd = ["sf", "deleguer", role, "--dossier", dossier, "--brief", fichier] + (["--auteur", auteur] if auteur else [])
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=DELAI_SF)
        except subprocess.TimeoutExpired:
            return sortir("indisponible", resume=f"sf deleguer trop long (> {DELAI_SF} s)")
        sortie = (r.stdout + r.stderr).strip()
        if r.returncode == 3:
            return sortir("repli", resume=sortie[:300])
        if r.returncode != 0:
            return sortir("indisponible", resume=f"sf deleguer code {r.returncode} : {sortie[:300]}")
        m_id = re.search(r"deleguer (\S+) :", sortie)
        m_rap = re.search(r"rapport (\S+)\s*$", sortie)
        if not m_id or not m_rap or not os.path.exists(m_rap.group(1)):
            return sortir("indisponible", resume=f"sortie de sf illisible : {sortie[:300]}")
        ident, rapport = m_id.group(1), lire_rapport(m_rap.group(1))

        # 4-5. Preuve relancée ici, sans croire le rapport.
        problemes = []
        if role == "ecrire":
            vert, preuve = preuve_ecrire(dossier, avant, tests_cmd)
        elif role == "relire":
            vert, preuve, problemes = preuve_relire(dossier, rapport)
        else:
            vert, preuve = bool(rapport["fait_cle"].strip()), "fait clé " + ("présent" if rapport["fait_cle"].strip() else "vide")
        subprocess.run(["sf", "preuve", ident, "vert" if vert else "rouge"], capture_output=True, text=True)

        resume = f"{rapport['resume'][:400]} | preuve {'verte' if vert else 'rouge'} : {preuve}"
        champs = {"id": ident, "modele": rapport["modele"], "resume": resume}
        if role == "relire" and vert:
            champs["findings"] = problemes
        return sortir("rapport" if vert else "rouge", **champs)
    finally:
        os.unlink(fichier)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
