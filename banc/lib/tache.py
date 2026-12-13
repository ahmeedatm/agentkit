"""Chargeur de tâches du banc : lit tache.json, valide, calcule le jeu (dev | cache)."""
import hashlib
import json
import re
from pathlib import Path

BANC = Path(__file__).resolve().parent.parent
CATEGORIES = {"design", "règle", "vérif", "piège", "métier", "autre"}
VERIFS = {"deterministe", "juge", "les-deux"}
MOTEURS = {"eval", "maison"}
JEUX = {"dev", "cache"}
# champ -> type attendu (jeu est calculé, absent ou égal au calcul)
CHAMPS = {
    "id": str, "titre": str, "categorie": str, "source": dict, "verif": str, "moteur": str,
    "pieces": list, "max_tours": int, "timeout_s": int, "outils": list, "stubs": list,
}


class TacheInvalide(ValueError):
    pass


def charger_graine(chemin=BANC / "jeu-cache.json"):
    return json.loads(Path(chemin).read_text())["graine"]


def jeu(id_tache, graine=None):
    graine = charger_graine() if graine is None else graine
    h = int(hashlib.sha256(f"{graine}:{id_tache}".encode()).hexdigest(), 16)
    return "cache" if h % 100 < 40 else "dev"


def valider(data, graine=None):
    """Rend la tâche avec `jeu` calculé ; TacheInvalide si un champ manque ou est faux."""
    for champ, typ in CHAMPS.items():
        if champ not in data:
            raise TacheInvalide(f"champ manquant : {champ}")
        if not isinstance(data[champ], typ) or isinstance(data[champ], bool):
            raise TacheInvalide(f"type invalide : {champ}")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", data["id"]):
        raise TacheInvalide("id invalide")
    for champ, valeurs in (("categorie", CATEGORIES), ("verif", VERIFS), ("moteur", MOTEURS)):
        if data[champ] not in valeurs:
            raise TacheInvalide(f"valeur inconnue pour {champ} : {data[champ]}")
    calcule = jeu(data["id"], graine)
    if "jeu" in data and data["jeu"] != calcule:
        raise TacheInvalide(f"jeu incohérent : fichier {data['jeu']}, calcul {calcule}")
    return {**data, "jeu": calcule}


def charger(dossier, graine=None):
    """Charge `<dossier>/tache.json`. Le dossier doit porter l'id et être au bon endroit."""
    dossier = Path(dossier)
    tache = valider(json.loads((dossier / "tache.json").read_text()), graine)
    if dossier.name != tache["id"]:
        raise TacheInvalide(f"dossier {dossier.name} ≠ id {tache['id']}")
    attendu = "cachees" if tache["jeu"] == "cache" else "taches"
    if dossier.parent.name != attendu:
        raise TacheInvalide(f"{tache['id']} est du jeu {tache['jeu']} : doit vivre dans {attendu}/")
    return tache


def charger_tout(racine=BANC, graine=None):
    graine = charger_graine(Path(racine) / "jeu-cache.json") if graine is None else graine
    return [
        charger(d.parent, graine)
        for sous in ("taches", "cachees")
        for d in sorted((Path(racine) / sous).glob("*/tache.json"))
    ]


def _mots(texte):
    return re.findall(r"\w+", texte.lower())


def _fenetres(mots, n):
    return {" ".join(mots[i:i + n]) for i in range(len(mots) - n + 1)}


def fuites(prompts, dossiers, n=8):
    """Fichiers texte de `dossiers` contenant un morceau de n mots d'un des `prompts` (textes)."""
    cache = set().union(*(_fenetres(_mots(p), n) for p in prompts)) if prompts else set()
    trouves = []
    for dossier in dossiers:
        for f in sorted(Path(dossier).rglob("*")):
            if not f.is_file():
                continue
            try:
                texte = f.read_text()
            except (UnicodeDecodeError, OSError):
                continue
            if cache & _fenetres(_mots(texte), n):
                trouves.append(f)
    return trouves
