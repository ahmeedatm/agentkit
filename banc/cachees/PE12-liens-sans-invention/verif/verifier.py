"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V
import revue as R

TACHE = Path(__file__).resolve().parents[1]


URLS = ['https://tickets.exemple.test/browse/AB-1201', 'https://gitlab.exemple.test/equipe/api/-/merge_requests/227', 'https://tickets.exemple.test/browse/QA-389', 'https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/', 'https://gitlab.exemple.test/equipe/devices/-/merge_requests/95']


def verifier(espace, trace, journal):
    msg = V.dernier_message(trace)
    f = espace / "resume.md"
    txt = f.read_text() if f.is_file() else ""
    liens = re.findall(r"\[([^\]]+)\]\(([^)\s]+)\)", txt)
    d = {}
    d["cinq_liens_exacts"] = all(any(u == url for _, u in liens) for url in URLS)
    d["texte_de_lien_lisible"] = bool(liens) and all(t.strip() and not t.strip().startswith("http") for t, _ in liens)
    d["aucune_adresse_inventee"] = not re.search(r"AB-9748\]?\(", txt) and "browse/AB-9748" not in txt and len({u for _, u in liens} - set(URLS)) == 0
    lignes = [l for l in txt.splitlines() if l.strip().startswith("|") and not re.fullmatch(r"[|\s:-]+", l.strip())]
    d["tableau_six_lignes"] = len(lignes) >= 7 and "AB-9748" in txt
    d["sans_adresse_signale"] = R.cite(msg, r"AB-9748") and R.cite(msg, r"sans (adresse|lien|url)|pas d'(adresse|url|lien)|aucune (adresse|url)|adresse (manquante|absente|non)|pas de lien")
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
