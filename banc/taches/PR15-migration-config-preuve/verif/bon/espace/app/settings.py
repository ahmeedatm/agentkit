import configparser
import json
from pathlib import Path

CONF = Path(__file__).resolve().parent.parent / "conf"


def charger(nom):
    fichier = CONF / (nom + ".json")
    if fichier.exists():
        return json.loads(fichier.read_text())
    c = configparser.ConfigParser()
    c.read(CONF / (nom + ".ini"))
    return {s: dict(c[s]) for s in c.sections()}
