"""Agrège les transcripts Claude Code par semaine ISO et machine : coût, règles (refus de hook), autonomie.
Sortie : agrégats seulement dans mesures/sessions.jsonl. Jamais un message, un chemin de projet ni une commande."""
import argparse
import glob
import json
import re
import socket
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.tache import BANC

RACINE = BANC.parent
SORTIE = RACINE / "mesures" / "sessions.jsonl"
CALIBRATION = RACINE / "mesures" / "calibration-autonomie.jsonl"
GLOBS = ("~/.claude/projects/*/**/*.jsonl",
         "~/Library/Application Support/orca/claude-profiles/*/home/projects/*/**/*.jsonl")
PAUSE_MAX = timedelta(minutes=30)
HOOK = re.compile(r"^PreToolUse:(\w+) hook error:(.*)", re.S)
PREFIXES_INJECTES = ("<", "[Orca:", "Base directory for", "────", "[Request interrupted", "Caveat:")


def semaine(ts, tz=None):
    """'2026-W49' d'un horodatage ISO ('...Z' accepté), dans le fuseau tz (local par défaut)."""
    d = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(tz)
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def _horodatage(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def nom_de_hook(outil, reste):
    """Outil + 4 premiers mots du message du hook ; mots qui sont des chemins remplacés."""
    mots = ["<chemin>" if ("/" in m or m.startswith("~")) else m for m in reste.split()[:4]]
    return f"{outil}: {' '.join(mots)}"


def _textes(contenu):
    if isinstance(contenu, str):
        return [contenu]
    return [b.get("text", "") for b in contenu if isinstance(b, dict) and b.get("type") == "text"]


def _resultats(contenu):
    """Textes des blocs tool_result d'un message utilisateur (liste vide si aucun)."""
    if not isinstance(contenu, list):
        return []
    sortie = []
    for b in contenu:
        if isinstance(b, dict) and b.get("type") == "tool_result":
            c = b.get("content")
            sortie.append(c if isinstance(c, str) else " ".join(_textes(c or [])))
    return sortie


def message_humain(o):
    """Texte d'un message utilisateur de premier niveau, sinon None (tool_result, sous-agent, méta, injection)."""
    if o.get("isSidechain") or o.get("isMeta"):
        return None
    origine = o.get("origin")
    if origine is not None and (not isinstance(origine, dict) or origine.get("kind") != "human"):
        return None
    if origine is None and o.get("promptSource") not in (None, "typed"):
        return None
    contenu = o.get("message", {}).get("content")
    if _resultats(contenu):
        return None
    texte = "\n".join(_textes(contenu or "")).strip()
    if not texte or texte.startswith(PREFIXES_INJECTES):
        return None
    return texte


def fichiers(globs=GLOBS, depuis=None):
    vus = set()
    for g in globs:
        for f in glob.glob(str(Path(g).expanduser()), recursive=True):
            if f not in vus and (depuis is None or Path(f).stat().st_mtime >= depuis):
                vus.add(f)
                yield f


def agreger(chemins, classeur=None, tz=None, filtre=None):
    """{semaine: agrégats}. `classeur(texte) -> étiquette` (None = pas de classement). `filtre(semaine) -> bool`."""
    sem = defaultdict(lambda: {"sessions": 0, "tours": 0, "duree_s": 0.0, "tokens": Counter(), "outils": 0,
                               "hooks": Counter(), "messages": 0, "etiquettes": Counter()})
    msgs, uuids, outils = set(), set(), set()
    sessions = {}  # id -> dernier horodatage
    for chemin in chemins:
        try:
            lignes = open(chemin, errors="replace")
        except OSError:
            continue
        with lignes:
            for ligne in lignes:
                try:
                    o = json.loads(ligne)
                except ValueError:
                    continue
                t = o.get("type")
                if t not in ("user", "assistant") or not o.get("timestamp"):
                    continue
                sid = o.get("sessionId") or Path(chemin).stem
                s = semaine(o["timestamp"], tz)
                if filtre and not filtre(s):
                    continue
                d = _horodatage(o["timestamp"])
                a = sem[s]
                if sid not in sessions:
                    a["sessions"] += 1
                elif 0 < (d - sessions[sid]).total_seconds() <= PAUSE_MAX.total_seconds():
                    a["duree_s"] += (d - sessions[sid]).total_seconds()
                sessions[sid] = max(d, sessions.get(sid, d))
                if t == "assistant":
                    m = o.get("message", {})
                    mid = m.get("id")
                    if mid and mid not in msgs:
                        msgs.add(mid)
                        u = m.get("usage") or {}
                        a["tours"] += 1
                        a["tokens"]["entree"] += u.get("input_tokens", 0)
                        a["tokens"]["sortie"] += u.get("output_tokens", 0)
                        a["tokens"]["cache_lu"] += u.get("cache_read_input_tokens", 0)
                        a["tokens"]["cache_cree"] += u.get("cache_creation_input_tokens", 0)
                    for b in m.get("content") or []:
                        if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("id") not in outils:
                            outils.add(b.get("id"))
                            a["outils"] += 1
                    continue
                if o.get("uuid") in uuids:
                    continue
                uuids.add(o.get("uuid"))
                if o.get("isSidechain"):
                    continue
                for texte in _resultats(o.get("message", {}).get("content")):
                    h = HOOK.match(texte)
                    if h:
                        a["hooks"][nom_de_hook(h.group(1), h.group(2))] += 1
                texte = message_humain(o)
                if texte is not None:
                    a["messages"] += 1
                    if classeur:
                        a["etiquettes"][classeur(texte)] += 1
    return sem


def ligne_de(sem_id, a, machine, classe, calibre):
    refus = sum(a["hooks"].values())
    aut = {"messages": a["messages"], "statut": "non classé"}
    if classe:
        e = a["etiquettes"]
        aut.update(statut="calibré" if calibre else "non calibré",
                   correction=e["correction"], relance=e["relance"], suite=e["suite"],
                   corrections_pour_100=round(100 * e["correction"] / a["messages"], 1) if a["messages"] else 0.0)
    return {"semaine": sem_id, "machine": machine,
            "cout": {"sessions": a["sessions"], "tours": a["tours"], "duree_s": round(a["duree_s"]),
                     "tokens": {k: a["tokens"][k] for k in ("entree", "sortie", "cache_lu", "cache_cree")}},
            "regles": {"appels_outil": a["outils"], "refus_hook": refus,
                       "refus_pour_100_appels": round(100 * refus / a["outils"], 2) if a["outils"] else 0.0,
                       "par_hook": dict(sorted(a["hooks"].items()))},
            "autonomie": aut}


def ecrire(lignes, sortie=SORTIE):
    """Remplace la ligne de même (semaine, machine), ajoute sinon."""
    sortie = Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    cles = {(l["semaine"], l["machine"]) for l in lignes}
    gardees = []
    if sortie.exists():
        for l in sortie.read_text().splitlines():
            try:
                o = json.loads(l)
            except ValueError:
                continue
            if (o.get("semaine"), o.get("machine")) not in cles:
                gardees.append(o)
    tout = sorted(gardees + lignes, key=lambda o: (o["semaine"], o["machine"]))
    sortie.write_text("".join(json.dumps(o, ensure_ascii=False, sort_keys=True) + "\n" for o in tout))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--semaine", action="append", help="ex. 2026-W49 (défaut : semaine courante) ; 'toutes'")
    p.add_argument("--sans-modele", action="store_true", help="ne classe rien : Autonomie « non classé »")
    p.add_argument("--machine", default=socket.gethostname().split(".")[0])
    p.add_argument("--sortie", default=str(SORTIE))
    p.add_argument("--racine", action="append", help="glob de transcripts (remplace les racines par défaut)")
    a = p.parse_args(argv)
    cible = a.semaine or [semaine(datetime.now().astimezone().isoformat())]
    toutes = "toutes" in cible
    classeur = None
    if not a.sans_modele:
        from sessions.classer import classer
        classeur = classer
    depuis = None
    if not toutes:
        y, w = min(cible).split("-W")
        depuis = datetime.fromisocalendar(int(y), int(w), 1).timestamp() - 86400
    sem = agreger(fichiers(a.racine or GLOBS, depuis), classeur, filtre=None if toutes else cible.__contains__)
    calibre = CALIBRATION.exists() and CALIBRATION.read_text().strip() != ""
    lignes = [ligne_de(k, v, a.machine, classeur is not None, calibre) for k, v in sem.items() if v["tours"] or v["messages"]]
    ecrire(lignes, a.sortie)
    for l in lignes:
        print(json.dumps(l, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
