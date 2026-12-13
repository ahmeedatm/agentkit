# banc

Banc de mesure de la config Claude : tâches rejouables, statistiques, historique.
Design : `docs/specs/2026-12-05-stack-mesuree-design.md`. Plan : `docs/specs/2026-12-05-stack-mesuree-plan-C.md`.

- `lib/tache.py` : charge et valide `taches/<id>/tache.json`, calcule le jeu (dev ou caché) depuis la graine figée de `jeu-cache.json`, détecte les fuites du jeu caché dans le plugin.
- `stats.py` : statistiques (pass@1, pass^k, McNemar, permutation, bootstrap, Holm, kappa, bruit A contre A, effet minimal détectable). Stdlib seule.
- `notes/c0-spike.md` : réponses du spike du moteur.
- `taches/` jeu de développement, `cachees/` jeu caché : ne jamais lire `cachees/` en écrivant une règle.

Tests (Python 3.10, pytest) : `python3 -m pytest -q banc/tests`
