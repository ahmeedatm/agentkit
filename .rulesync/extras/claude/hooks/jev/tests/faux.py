"""Faux réseau Jev pour les tests : remplace urlopen, garde les requêtes vues."""
import json
import time

USAGE = {"input_tokens": 388, "output_tokens": 52}


class Reponse:
    def __init__(self, corps):
        self._corps = corps if isinstance(corps, bytes) else json.dumps(corps).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self):
        return self._corps


class Reseau:
    def __init__(self, corps=None, erreur=None, pause=0.0):
        self.corps, self.erreur, self.pause, self.requetes = corps, erreur, pause, []

    def __call__(self, requete, timeout=None):
        self.requetes.append((requete, timeout))
        time.sleep(self.pause)
        if self.erreur:
            raise self.erreur
        return Reponse(self.corps)

    def etats(self):
        return [json.loads(r.data)["state"] for r, _ in self.requetes]


def choix(nom, option, p, autres=()):
    """Réponse Jev à une question `choice` : `option` gagne avec la probabilité p."""
    probas = {option: p, **{a: (1 - p) / max(len(autres), 1) for a in autres}}
    return {nom: {"type": "choice", "choice": option, "confidence": p, "probabilities": probas}}


def noul(**valeurs):
    return {n: {"type": "noul", "noul": v} for n, v in valeurs.items()}


def charge(*reponses):
    return {"model": "jev-1", "answers": {k: v for r in reponses for k, v in r.items()}, "usage": USAGE}
