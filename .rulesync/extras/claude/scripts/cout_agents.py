"""Coût des sessions Claude Code du Mac, ventilé par session principale, agent et rôle de workflow.

Lit ~/.claude/projects/**.jsonl et compte en dollars au prix de l'API : une règle commune pour
comparer avant et après un changement, pas ce que l'abonnement facture.
Usage : python3 cout_agents.py 2026-10-13 2026-10-17   (début inclus, fin exclue)
"""
import collections
import json
import re
import statistics
import sys
from pathlib import Path

RACINE = Path.home() / ".claude" / "projects"
CARNET = Path.home() / ".claude" / "jev" / "decisions.jsonl"  # écrit par les crochets Jev (~/.local/share/agentkit/hooks/jev)
PRIX_JEV = 0.042  # $ par million de jetons (TypeSafe System One)
# $ par million de jetons : entrée, sortie, écriture cache, lecture cache (skill claude-api, 2026-10-06).
PRIX = {
    "claude-fable-5-1": (10.0, 50.0, 12.5, 0.25),
    "claude-opus-5-5": (4.0, 20.0, 5.0, 0.20),
    "claude-sonnet-5-5": (2.0, 10.0, 2.5, 0.20),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
}
PLANCHER_CACHE = 1_000_000  # en dessous, le taux d'un poste ne dit rien
_SUFFIXE = re.compile(r"(:[^:]*:\d+|:\d+)$")  # « verifier:justesse:0 » → « verifier »


def cout(model: str, usage: dict) -> float:
    prix = PRIX.get(model)
    if not prix:
        return 0.0
    jetons = (usage.get("input_tokens", 0), usage.get("output_tokens", 0),
              usage.get("cache_creation_input_tokens", 0), usage.get("cache_read_input_tokens", 0))
    return sum(n * p for n, p in zip(jetons, prix)) / 1e6


def _meta(fichier: Path) -> dict:
    try:
        return json.loads(fichier.with_name(fichier.stem + ".meta.json").read_text())
    except (OSError, ValueError):
        return {}


def poste(fichier: Path, racine: Path) -> str:
    parties = fichier.relative_to(racine).parts
    if "subagents" not in parties:
        return "session principale"
    meta = _meta(fichier)
    type_agent = meta.get("agentType", "?")
    if "workflows" in parties:
        role = _SUFFIXE.sub("", meta.get("description", "?"))[:40]
        return f"workflow:{role} / {type_agent}"
    return f"agent:{type_agent}"


def _reponses(fichier: Path):
    try:
        lignes = fichier.read_text(errors="ignore").splitlines()
    except OSError as err:
        print(f"illisible, ignoré : {fichier} ({err})", file=sys.stderr)
        return
    for texte in lignes:
        try:
            ligne = json.loads(texte)
        except ValueError:
            continue
        message = ligne.get("message")
        if isinstance(message, dict) and message.get("usage"):
            yield ligne, message


def _reponses_periode(racine: Path, depuis: str, jusqua: str):
    """(poste, modèle, usage) de chaque réponse de la période, une seule fois (sessions reprises = doublons)."""
    vus = set()
    for fichier in sorted(racine.rglob("*.jsonl")):
        cle_poste = poste(fichier, racine)
        for ligne, message in _reponses(fichier):
            if not depuis <= ligne.get("timestamp", "")[:10] < jusqua:
                continue
            cle = (message.get("id"), ligne.get("requestId"))
            if cle in vus:
                continue
            vus.add(cle)
            yield cle_poste, message.get("model", ""), message["usage"]


def mesurer(racine: Path, depuis: str, jusqua: str) -> dict:
    postes = collections.defaultdict(float)
    for cle_poste, model, usage in _reponses_periode(racine, depuis, jusqua):
        postes[cle_poste] += cout(model, usage)
    return dict(postes)


def mesurer_cache(racine: Path, depuis: str, jusqua: str) -> dict:
    """Par poste : jetons d'entrée, d'écriture et de lecture du cache, coût total et coût de l'écriture."""
    postes = collections.defaultdict(lambda: collections.Counter())
    for cle_poste, model, usage in _reponses_periode(racine, depuis, jusqua):
        ecriture = usage.get("cache_creation_input_tokens", 0)
        postes[cle_poste].update({
            "entree": usage.get("input_tokens", 0), "ecriture": ecriture,
            "lecture": usage.get("cache_read_input_tokens", 0), "cout": cout(model, usage),
            "cout_ecriture": cout(model, {"cache_creation_input_tokens": ecriture})})
    return {k: dict(v) for k, v in postes.items()}


def taux_lecture(c: dict) -> float:
    """Part des jetons d'entrée servie par le cache : lecture / (entrée + écriture + lecture)."""
    total = c["entree"] + c["ecriture"] + c["lecture"]
    return c["lecture"] / total if total else 0.0


def afficher_cache(cache: dict) -> None:
    somme = {k: sum(c[k] for c in cache.values()) for k in ("entree", "ecriture", "lecture", "cout", "cout_ecriture")}
    print(f"Cache : lecture {100 * taux_lecture(somme):.0f} % des jetons d'entrée, "
          f"écriture {100 * somme['cout_ecriture'] / (somme['cout'] or 1):.0f} % du coût")
    for nom, c in sorted(cache.items(), key=lambda p: taux_lecture(p[1])):
        if c["entree"] + c["ecriture"] + c["lecture"] >= PLANCHER_CACHE:
            print(f"  lecture {100 * taux_lecture(c):3.0f} %, écriture {100 * c['cout_ecriture'] / (c['cout'] or 1):.0f} % du coût "
                  f"({c['cout']:.1f} $, {(c['entree'] + c['ecriture'] + c['lecture']) / 1e6:.1f} M jetons)  {nom}")


def mesurer_jev(carnet: Path, depuis: str, jusqua: str) -> dict:
    """Décisions du carnet Jev sur la période : par crochet et par choix, part appliquée, erreurs, coût."""
    crochets = collections.defaultdict(lambda: {"total": 0, "appliquees": 0, "choix": collections.Counter()})
    erreurs, jetons, latences = 0, 0, []
    try:
        lignes = carnet.read_text(errors="ignore").splitlines()
    except OSError:
        lignes = []
    for texte in lignes:
        try:
            d = json.loads(texte)
        except ValueError:
            continue
        if not isinstance(d, dict) or not depuis <= str(d.get("ts", ""))[:10] < jusqua:
            continue
        jetons += d.get("jetons", 0)
        if d.get("choix") == "erreur":
            erreurs += 1
            continue
        c = crochets[d.get("crochet", "?")]
        c["total"] += 1
        c["appliquees"] += bool(d.get("applique"))
        c["choix"][d.get("choix", "?")] += 1
        latences.append(d.get("ms", 0))  # sans les erreurs : leurs délais fausseraient la médiane
    return {"decisions": sum(c["total"] for c in crochets.values()) + erreurs, "erreurs": erreurs,
            "crochets": {k: {**v, "choix": dict(v["choix"])} for k, v in crochets.items()},
            "ms_mediane": int(statistics.median(latences)) if latences else 0, "jetons": jetons,
            "cout": jetons * PRIX_JEV / 1e6}


def afficher_jev(bilan: dict) -> None:
    print(f"Jev : {bilan['decisions']} décisions, {bilan['erreurs']} erreurs, médiane {bilan['ms_mediane']} ms, "
          f"{bilan['cout']:.3f} $ ({bilan['jetons']} jetons)")
    for nom, c in sorted(bilan["crochets"].items()):
        choix = ", ".join(f"{n} {k}" for k, n in sorted(c["choix"].items(), key=lambda x: -x[1]))
        print(f"  {nom} : {c['total']} décisions, {c['appliquees']} appliquées "
              f"({100 * c['appliquees'] // c['total']} %) : {choix}")


def main(argv: list) -> int:
    if len(argv) != 3 or not all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", a) for a in argv[1:]):
        print(__doc__.strip().splitlines()[-1], file=sys.stderr)
        return 2
    postes = mesurer(RACINE, argv[1], argv[2])
    total = sum(postes.values()) or 1.0
    print(f"Total {argv[1]} → {argv[2]} : {sum(postes.values()):.0f} $")
    for nom, valeur in sorted(postes.items(), key=lambda p: -p[1]):
        if valeur >= 0.5:
            print(f"  {valeur:7.1f} $  {100 * valeur / total:4.1f} %  {nom}")
    cache = mesurer_cache(RACINE, argv[1], argv[2])
    if cache:
        afficher_cache(cache)
    bilan = mesurer_jev(CARNET, argv[1], argv[2])
    if bilan["decisions"]:
        afficher_jev(bilan)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
