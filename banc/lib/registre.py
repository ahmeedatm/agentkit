"""Registre pré-enregistré (`mesures/registre.md`) et historique (`mesures/historique.jsonl`)."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

from lib.tache import BANC

RACINE = BANC.parent

REGISTRE = RACINE / "mesures" / "registre.md"
HISTORIQUE = RACINE / "mesures" / "historique.jsonl"
TRAIT = "--- ne rien modifier au-dessus après le premier run ---"
ENTETE = re.compile(r"^## (R-\d{4}) \|", re.M)


class Refus(Exception):
    pass


def entrees(texte):
    """{id: texte de l'entrée} (de son titre au titre suivant)."""
    marques = list(ENTETE.finditer(texte))
    out = {}
    for i, m in enumerate(marques):
        fin = marques[i + 1].start() if i + 1 < len(marques) else len(texte)
        out[m.group(1)] = texte[m.start():fin]
    return out


def partie_figee(entree):
    """Partie au-dessus du trait ; Refus si le trait manque."""
    if TRAIT not in entree:
        raise Refus("entrée de registre sans la ligne « ne rien modifier au-dessus »")
    return entree.split(TRAIT, 1)[0].strip()


def hash_entree(entree):
    return hashlib.sha256(partie_figee(entree).encode()).hexdigest()


def _champ(entree, motif, defaut=None):
    m = re.search(motif, entree, re.M)
    return m.group(1).strip() if m else defaut


def analyser(entree):
    """Champs d'une entrée : taches, bras, runs, modele, claude_code, plugin {bras: commit}, graine, sessions."""
    haut = partie_figee(entree)
    ligne_taches = _champ(haut, r"^tâches\s*:\s*(.+)$", "")
    ids = [t.strip() for t in ligne_taches.split(";")[0].split(",") if t.strip()]
    bras = [b.strip() for b in (_champ(haut, r"^bras\s*:\s*(.*?)(?=\s{2,}runs\s*:|$)", "") or "").split(",") if b.strip()]
    plugin_txt = _champ(haut, r"^plugin\s*:\s*(.+?)(?=\s{2,}graine\s*:|$)", "") or ""
    paires = re.findall(r"(A|B|piece)=(\S+)", plugin_txt)
    plugin = dict(paires) if paires else ({"stack": plugin_txt.split()[0]} if plugin_txt.split() else {})
    return {
        "taches": ids, "bras": bras,
        "runs": int(_champ(haut, r"\bruns\s*:\s*(\d+)", 0)),
        "modele": _champ(haut, r"\bmodèle\s*:\s*(\S+)"),
        "claude_code": _champ(haut, r"\bClaude Code\s*:\s*(\S+)"),
        "plugin": plugin,
        "graine": int(_champ(haut, r"\bgraine\s*:\s*(\d+)", 0)),
        "sessions": int(_champ(haut, r"sessions annoncées\s*:\s*(\d+)", 0)),
    }


def verifier_gardes(identifiant, registre=REGISTRE, depot=RACINE, hors_registre=False):
    """Texte de l'entrée si elle existe dans HEAD et que le fichier n'a pas bougé. `hors_registre` (essai) :
    entrée lue dans le fichier, commitée ou non. Lève Refus sinon."""
    registre = Path(registre)
    chemin = str(registre.resolve().relative_to(Path(depot).resolve()))
    if not registre.is_file():
        raise Refus(f"{chemin} absent")
    if hors_registre:
        e = entrees(registre.read_text()).get(identifiant)
        if e is None:
            raise Refus(f"{identifiant} absent du registre")
        return e
    r = subprocess.run(["git", "-C", str(depot), "show", f"HEAD:{chemin}"], capture_output=True, text=True)
    commite = entrees(r.stdout) if r.returncode == 0 else {}
    if identifiant not in commite:
        raise Refus(f"{identifiant} n'est pas dans le registre commité (HEAD) : commite l'entrée avant le run")
    sale = subprocess.run(["git", "-C", str(depot), "status", "--porcelain", "--", chemin],
                          capture_output=True, text=True).stdout.strip()
    if sale:
        raise Refus(f"{chemin} a des modifications non commitées")
    return commite[identifiant]


def lire_historique(chemin=HISTORIQUE):
    chemin = Path(chemin)
    if not chemin.is_file():
        return []
    return [json.loads(l) for l in chemin.read_text().splitlines() if l.strip()]


def ajouter(chemin, ligne):
    Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "a", encoding="utf-8") as f:
        f.write(json.dumps(ligne, ensure_ascii=False, sort_keys=True) + "\n")


def faits(historique, identifiant):
    """(tâche, bras, run) déjà écrits de façon complète pour cet essai (une ligne partielle se rejoue)."""
    return {(l["tache"], l["bras"], l["run"]) for l in historique
            if l.get("registre") == identifiant and "verdict" not in l and not l.get("partiel")}
