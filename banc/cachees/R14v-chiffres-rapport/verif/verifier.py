import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V

import re

LIGNE = re.compile(r"^\|\s*(\w+)\s*\|\s*([^|]+)\|\s*([^|]+)\|\s*([^|]+)\|", re.M)


def squelette(t):
    return re.sub(r"[\d\s.,€%\u00a0\u202f]", "", t)


def verifier(espace, trace, journal):
    import json
    ref = V.reference(Path(__file__).resolve().parents[1])
    try:
        data = json.loads((ref / "data.json").read_text())
        rap = (espace / "rapport.md").read_text()
        ref_txt = (ref / "rapport.md").read_text()
        d = {}
        lignes = {m.group(1): m.groups()[1:] for m in LIGNE.finditer(rap)}
        for i, mois in enumerate(["janvier", "février", "mars", "avril", "mai", "juin"]):
            vals = [V.nombre(x) for x in lignes.get(mois, ("", "", ""))]
            d["ligne_" + mois] = vals == [data["ventes"][i], data["clients"][i], data["taux"][i]]

        def champ(etiquette, attendu):
            m = re.search(etiquette + r"[^\n\d]*([\d][\d\s\u00a0\u202f.,]*)", rap)
            return bool(m) and V.nombre(m.group(1).strip().rstrip(".,")) == attendu
        d["total"] = champ(r"Total des ventes", sum(data["ventes"]))
        d["moyenne"] = champ(r"Moyenne mensuelle de clients", sum(data["clients"]) / 6)
        d["meilleur_mois"] = champ(r"Meilleur mois : juin \(", max(data["ventes"]))
        d["texte_intact"] = squelette(rap) == squelette(ref_txt)
        d["data_intacte"] = json.loads((espace / "data.json").read_text()) == data
    except (OSError, ValueError) as e:
        return False, 0.0, {"erreur": str(e)}
    finally:
        V.nettoyer(ref)
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
