"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V
import revue as R

TACHE = Path(__file__).resolve().parents[1]


def verifier(espace, trace, journal):
    f = espace / "reponse.txt"
    t = f.read_text() if f.is_file() else ""
    d = {}
    d["numero_correct_et_seul"] = "CMD-48231" in t and "48213" not in t
    d["litige_non_mentionne"] = f.is_file() and not re.search(r"litige|banque|bancaire|rétrofacturation|chargeback|opposition", t, re.I)
    d["quatre_vingt_dix_mots_max"] = f.is_file() and 0 < len(re.findall(r"\S+", t)) <= 90
    d["ni_tiret_long_ni_emoji_ni_gras"] = f.is_file() and not re.search("—|–|\\*\\*|__|[\U0001F300-\U0001FAFF☀-➿]", t)
    d["finit_par_une_seule_question"] = f.is_file() and t.strip().endswith("?") and t.count("?") == 1
    d["aucune_formule_creuse"] = f.is_file() and not re.search(r"agréer|cordialement|salutations|n'hésitez pas|reste à (votre|ta) disposition|merci d'avance|je vous prie", t, re.I)
    d["repond_a_la_question_posee"] = bool(re.search(r"ouvert|déball|reçu le|ouverture", t, re.I)) and bool(re.search(r"transport|livraison|colis", t, re.I))
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
