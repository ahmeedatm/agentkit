"""Point d'entrée des crochets. Tout échec est avalé : jamais de crash, jamais de blocage (pas d'exit 2).
Sortie 0 (1 seulement pour un crochet inconnu) ; `aiguille` n'écrit rien quand il n'a rien à dire."""
import json
from typing import Optional

from . import aiguille, boucle, branche, modele
from .contexte import Contexte

CROCHETS = {"aiguille": aiguille, "modele": modele, "boucle": boucle, "branche": branche}


def main(argv: list, entree_texte: str, ctx: Optional[Contexte] = None) -> tuple:
    """(code de sortie, texte pour stdout)."""
    crochet = argv[0] if argv else ""
    if crochet not in CROCHETS:
        return 1, ""
    try:
        entree = json.loads(entree_texte)
        if not isinstance(entree, dict):
            return 0, ""
        sortie = CROCHETS[crochet].executer(entree, ctx or Contexte())
    except Exception:
        return 0, ""
    return 0, (json.dumps(sortie) if sortie else "")
