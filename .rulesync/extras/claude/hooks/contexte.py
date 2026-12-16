#!/usr/bin/env python3
"""Injecte les règles du plugin : `commun`, plus `perso` en contexte perso, plus `canal/<canal>.md`.

  contexte.py --morceau <i>

SessionStart : détecte le contexte (remote git de $AGENTKIT_HOTE_BOULOT ou dossier de contexte-boulot.txt, sinon
perso), découpe rules/commun/*.md (+ rules/perso/*.md en perso) en morceaux de 9 500 caractères au plus et rend le
morceau i. Un hook par morceau dans hooks.json : l'injection d'un hook ne passe en ligne que sous ~10 000
caractères, et les hooks d'un même événement s'additionnent. Morceau vide : aucune sortie.
Front matter d'une règle : `paths:` (jamais injectée, Claude Code la charge par chemin) ; `a-la-demande: <quand la
lire>` (une ligne d'index avec son chemin absolu au lieu du texte, regroupée en fin de contexte) ; `si-chemin: <chemin>`
(injectée seulement si ce chemin existe sur la machine : règle propre à un poste).
Canal (orca ou terminal) : lu dans l'environnement. Sa règle rules/canal/<canal>.md est injectée après les autres, sauf avec --perso-seul.
Journal : ~/.local/state/agentkit/contexte.jsonl. Fail-open : erreur = commun seul, sortie 0, une ligne sur stderr.
Python 3.9, bibliothèque standard seule.
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

LIMITE = 9500
NB_SESSION_START = 10   # hooks SessionStart de hooks.json
HOTE_BOULOT = os.environ.get("AGENTKIT_HOTE_BOULOT") or os.environ.get("ASIF_HOTE_BOULOT", "")   # vide : aucun contexte « boulot » ; repli : ancien nom de la variable
REMOTE_BOULOT = re.compile(r"(^|[@/])" + re.escape(HOTE_BOULOT) + r"([:/]|$)") if HOTE_BOULOT else None
LISTE_DOSSIERS = "contexte-boulot.txt"
RACINE = Path(__file__).resolve().parent.parent


def remotes(cwd):
    """URLs des remotes git du dossier (vide si ce n'est pas un dépôt ou si git manque)."""
    try:
        p = subprocess.run(["git", "-C", cwd, "config", "--get-regexp", r"^remote\..*\.url$"],
                           capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return []
    return [l.split(None, 1)[1].strip() for l in p.stdout.splitlines() if " " in l]


def dossiers_boulot(racine, home):
    """Dossiers de travail connus (contexte-boulot.txt) ; fichier absent = aucun, autre erreur = exception."""
    try:
        texte = (Path(racine) / LISTE_DOSSIERS).read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    bruts = [l.strip() for l in texte.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    return [(b, os.path.realpath(b.replace("~", home, 1) if b.startswith("~") else b)) for b in bruts]


def detecter(cwd, racine, home=None):
    """(contexte, motif) : boulot si un remote pointe sur $AGENTKIT_HOTE_BOULOT ou si cwd est sous un dossier connu."""
    home = home or os.path.expanduser("~")
    for url in (remotes(cwd) if REMOTE_BOULOT else []):
        if REMOTE_BOULOT.search(url):
            return "boulot", "remote %s" % HOTE_BOULOT
    reel = os.path.realpath(cwd)
    for brut, dossier in dossiers_boulot(racine, home):
        if reel == dossier or reel.startswith(dossier.rstrip(os.sep) + os.sep):
            return "boulot", "dossier %s" % brut
    return "perso", "aucun remote %s, hors dossiers connus" % HOTE_BOULOT


def detecter_canal(env):
    """(canal, motif) : orca ou terminal."""
    for cle in sorted(env):
        if cle.startswith("ORCA_") and env[cle]:
            return "orca", cle
    if env.get("TERM_PROGRAM") == "Orca":
        return "orca", "TERM_PROGRAM=Orca"
    return "terminal", "aucune variable d'IDE"


def regles(racine, contextes):
    """[(commun/x.md, texte)] : fichiers de chaque dossier dans l'ordre donné puis l'ordre du nom.
    Ne sont pas injectés en entier : un fichier à front matter `paths:` (Claude Code le charge par chemin), un fichier
    `a-la-demande:` (une ligne d'index suffit, voir `regles_a_la_demande`), un fichier dont `si-chemin:` n'existe
    pas sur cette machine, ni un sous-dossier."""
    sortie = []
    for ctx in contextes:
        for chemin in sorted((Path(racine) / "rules" / ctx).glob("*.md")):
            sortie.append(_lire(racine, chemin, "%s/%s" % (ctx, chemin.name)))
    return [x for x in sortie if x]


def _entete(texte):
    """{clé: valeur} du front matter (`---` en tête, une ligne `clé: valeur` chacune). {} sans front matter."""
    if not texte.startswith("---"):
        return {}
    return {m.group(1): m.group(2).strip().strip("\"'") for m in re.finditer(r"(?m)^([a-z-]+):[ \t]*(.*)$", texte.split("\n---", 1)[0])}


def _charger(racine, chemin):
    """(texte, entête) d'une règle, ou None si elle n'est pas pour cette session (`paths:`, `si-chemin:` absent)."""
    with open(str(chemin), encoding="utf-8", newline="") as f:
        texte = f.read().replace("${CLAUDE_PLUGIN_ROOT}", str(racine))   # variable non développée dans le contexte injecté
    entete = _entete(texte)
    if "paths" in entete:
        return None
    if "si-chemin" in entete and not os.path.exists(os.path.expanduser(entete["si-chemin"])):
        return None
    return texte, entete


def _lire(racine, chemin, nom):
    """(nom, texte) d'une règle injectée en entier, ou None (`paths:`, `si-chemin:` absent, `a-la-demande:`)."""
    r = _charger(racine, chemin)
    return None if r is None or r[1].get("a-la-demande") else (nom, r[0])


def regles_a_la_demande(racine, contextes):
    """[(nom, quand lire, chemin absolu)] des règles à front matter `a-la-demande: <quand la lire>`."""
    sortie = []
    for ctx in contextes:
        for chemin in sorted((Path(racine) / "rules" / ctx).glob("*.md")):
            r = _charger(racine, chemin)
            if r is not None and r[1].get("a-la-demande"):
                sortie.append(("%s/%s" % (ctx, chemin.name), r[1]["a-la-demande"], str(chemin)))
    return sortie


def index_a_la_demande(entrees, racine=None):
    """[(nom, texte)] : une seule section, une ligne par règle (chemin absolu, quand la lire). [] sans règle."""
    if not entrees:
        return []
    lignes = "".join("- %s : %s\n" % (chemin, quand) for _, quand, chemin in entrees)
    return [("à lire à la demande", "Non chargées : le cas se présente, lis le fichier (Read) AVANT d'agir. `${CLAUDE_PLUGIN_ROOT}` y vaut %s.\n" % racine + lignes)]


def regle_canal(racine, canal):
    """[(canal/<canal>.md, texte)] : la règle du canal, ou [] si elle manque ou est illisible (fail-open)."""
    try:
        r = _lire(racine, Path(racine) / "rules" / "canal" / ("%s.md" % canal), "canal/%s.md" % canal)
    except OSError:
        return []
    return [r] if r else []


def _lignes(texte, limite):
    """Lignes (fin de ligne gardée). Une ligne plus longue que la limite est coupée : dernier recours."""
    maxi = max(limite - 300, limite // 2)
    for ligne in texte.splitlines(True):
        while len(ligne) > maxi:
            yield ligne[:maxi]
            ligne = ligne[maxi:]
        yield ligne


def decouper(fichiers, debut="", limite=LIMITE):
    """Morceaux de `limite` caractères au plus, chacun ouvert par `debut`. Chaque fichier garde son entête ;
    coupé, la suite reprend la sienne (« (suite) »). La coupure tombe sur une fin de ligne."""
    morceaux, cour = [], debut
    for nom, texte in fichiers:
        suite = ouvert = False
        for ligne in _lignes(texte, limite):
            entete = "" if ouvert else "%s## Règles : %s%s\n\n" % ("\n" if cour else "", nom, " (suite)" if suite else "")
            if cour != debut and len(cour) + len(entete) + len(ligne) > limite:
                morceaux.append(cour)
                cour, ouvert, suite = debut, False, True
                entete = "%s## Règles : %s (suite)\n\n" % ("\n" if cour else "", nom)
            cour += entete + ligne
            ouvert = True
        if cour != debut and not cour.endswith("\n"):
            cour += "\n"
    if cour != debut:
        morceaux.append(cour)
    return morceaux


def numeroter(fichiers, ligne):
    """Morceaux dont chacun commence par `ligne` et son rang (« · partie 02/08 »). Les hooks d'un événement
    tournent en parallèle et leurs sorties arrivent dans l'ordre où ils finissent : chaque morceau porte donc le
    contexte et son rang, et la première ligne du contexte injecté est toujours la ligne de contexte."""
    reserve = ligne + " · partie 00/00\n"
    morceaux = decouper(fichiers, reserve)
    return [m.replace(reserve, "%s · partie %02d/%02d\n" % (ligne, i + 1, len(morceaux)), 1)
            for i, m in enumerate(morceaux)]


def lire_entree(flux):
    try:
        donnees = json.loads(flux.read() or "{}")
    except ValueError:
        return {}
    return donnees if isinstance(donnees, dict) else {}


def ecrire_journal(home, entree):
    chemin = Path(home) / ".local" / "state" / "agentkit" / "contexte.jsonl"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(str(chemin), "a", encoding="utf-8") as f:
        f.write(json.dumps(entree, ensure_ascii=False) + "\n")


def emettre(evenement, texte):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": evenement, "additionalContext": texte}},
                     ensure_ascii=False))


def journaliser(home, i, evenement, sid, ctx, motif, cwd, canal):
    if i not in (0, -1):
        return
    try:
        ecrire_journal(home, {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "session": sid,
                              "evenement": evenement, "contexte": ctx, "motif": motif, "canal": canal, "cwd": cwd})
    except OSError as e:
        print("contexte.py : journal illisible (%s)" % e, file=sys.stderr)


def session_start(i, sid, cwd, home, perso_seul=False, env=None):
    """Morceau i des règles commun + contexte détecté + règle du canal (ou perso seul quand commun est statique)."""
    try:
        canal, _ = detecter_canal(os.environ if env is None else env)
    except Exception:  # fail-open : canal illisible = terminal
        canal = "terminal"
    suffixe = " \u00b7 canal %s" % canal
    try:
        ctx, motif = detecter(cwd, RACINE, home)
        if perso_seul:
            if ctx != "perso":
                journaliser(home, i, "SessionStart", sid, ctx, motif, cwd, canal)
                return
            contextes, ligne = ("perso",), "Contexte : %s (%s)%s" % (ctx, motif, suffixe)
        else:
            contextes, ligne = (("commun", "perso") if ctx == "perso" else ("commun",)), "Contexte : %s (%s)%s" % (ctx, motif, suffixe)
    except Exception as e:  # fail-open : commun seul (ou rien en perso_seul)
        print("contexte.py : détection impossible, commun seul (%s)" % e, file=sys.stderr)
        if perso_seul:
            return
        ctx, motif = "commun", "erreur de détection"
        contextes, ligne = ("commun",), "Contexte : commun seul (erreur de détection)" + suffixe
    journaliser(home, i, "SessionStart", sid, ctx, motif, cwd, canal)
    fichiers = (regles(RACINE, contextes) + ([] if perso_seul else regle_canal(RACINE, canal))
                + index_a_la_demande(regles_a_la_demande(RACINE, contextes), RACINE))
    morceaux = numeroter(fichiers, ligne)
    if i == -1:
        if morceaux:
            emettre("SessionStart", "\n\n".join(morceaux))
        return
    if i < len(morceaux):
        emettre("SessionStart", morceaux[i])


def main(argv, flux):
    perso_seul = "--perso-seul" in argv
    if "--tout" in argv:
        i = -1
    else:
        try:
            i = int(argv[argv.index("--morceau") + 1])
        except (ValueError, IndexError):
            print("usage : contexte.py (--morceau <i> | --tout) [--perso-seul]", file=sys.stderr)
            return 0
    entree = lire_entree(flux)
    home = os.path.expanduser("~")
    cwd = entree.get("cwd") or os.getcwd()
    sid = re.sub(r"[^A-Za-z0-9_-]", "", str(entree.get("session_id") or "")) or "sans-session"
    try:
        session_start(i, sid, cwd, home, perso_seul=perso_seul)
    except Exception as e:  # fail-open
        print("contexte.py : %s" % e, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], sys.stdin))
