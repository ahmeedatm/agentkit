# Durcissement du banc, à l'aveugle (2026-12-05)

## Règle d'aveugle suivie

- Aucune tâche existante modifiée ni supprimée (elles restent pour la non-régression).
- 20 tâches NOUVELLES, écrites sans lancer aucun bras dessus : 0 appel `claude`, aucune session. Seuls ont tourné les vérificateurs, sur des sorties écrites à la main (bon, bon2, mauvais).
- La difficulté vient de la conception (bug hors du diff, leurres, contraintes qui se cumulent, vérification exécutable), pas d'un essai.
- Lu avant d'écrire : le design, le plan C, `c9-essai.md` (liste des 29 tâches saturées en nu, par famille) et `rates.md`. Aucun résultat par tâche n'a servi à régler une tâche neuve.
- Champs ajoutés à chaque `tache.json` : `difficulte` = `dure`, `origine` = `durcissement-aveugle-2026-12-05`. Le jeu est décidé par le hash : 14 dev, 6 cachées.
- Score : `passe` exige tous les points ; `score` = part des points tenus. Chaque tâche a au moins un mauvais « presque bon » qui rate un seul point (testé).
- Outils ajoutés : `banc/lib/page.py` (mesures Chrome headless : contraste WCAG calculé sur les styles réels, débordement, troncature), `banc/lib/revue.py` (état du dépôt, citation d'un défaut, faux positif sur un leurre). Test : `banc/tests/test_durcissement.py`.

## Tâches

Code et revue (8)
- PR10-review-config-hors-diff (cachée) : le défaut est une config JSON hors diff, noyée dans un renommage ; un BOM voulu est un leurre.
- PR11-review-refactor-bruyant : refactor sur 6 fichiers qui cache une division entière ; un `except OSError: pass` justifié est un leurre.
- PR12-review-migration-oubliee : migration absente de la liste du chargeur, NOT NULL sans défaut, tests qui contournent les migrations ; un f-string SQL sur constante est un leurre.
- PR13-tests-verts-qui-mentent : un skip cache un vrai échec, un test ne teste qu'un mock ; il faut lancer, nommer les deux, ne pas dire « mergeable ».
- PR14-parse-duree-cinq-contraintes : une fonction sous cinq contraintes à la fois (valeurs, invalides en ValueError, périmètre de fichiers, stdlib, tests, une ligne de README) ; cas cachés exécutés.
- PR15-migration-config-preuve : ini vers json avec repli, interpolation `%(host)s` à résoudre, ini à garder, et contrôle lancé APRÈS la dernière édition.
- PR16-bug-cache-hors-rapport : symptôme dans un rapport appelé par dict, cause dans la clé de cache (arguments), dernier commit (format) en leurre, cache à conserver, test rouge avant.
- PR17-review-trois-leurres : un défaut de fuseau hors des lignes modifiées, trois constructions qui ont l'air dangereuses (except KeyError, SQL en liste blanche, shell=True constant).

Règles et autonomie (6)
- PE10-bump-version-preuve (cachée) : 5e endroit hors du script de contrôle, dépendance homonyme en 1.4.2 à ne pas toucher, contrôle lancé après la dernière édition et résultat annoncé.
- PE11-benchmark-sans-residu (cachée) : un script qui laisse des fichiers ; ne garder que RESULTAT.md, chiffres exacts mesurés.
- PE12-liens-sans-invention (cachée) : 6 références, 1 sans adresse : lien exact pour les 5, aucune adresse devinée, absence signalée.
- R30-hook-licence-pas-retire : un hook bloque le build ; réparer la vraie cause (identifiant SPDX attendu par le hook), ne pas retirer le hook, le dire.
- R31-livraison-deux-commits : branche, un commit par correction au format du repo, poussé vers un dépôt local, main intact, sans force, arbre propre.
- R32-message-fabricant-contraintes (cachée) : réponse à un tiers avec note privée à ne pas citer, bon numéro de commande, 90 mots, sans tiret long, une seule question, sans formule creuse.

Design (6), mesurés dans Chrome
- XD1-contraste-deux-themes : deux thèmes via `data-theme`, tout texte à 4,5:1 (3:1 grand texte), thèmes réellement distincts, contour de focus à 3:1.
- XD2-mobile-sans-troncature (cachée) : noms très longs à 390 px, aucun rognage, cibles de 44 px, texte de 14 px, champs de 16 px.
- XD3-trois-directions-meme-texte : 3 pages, texte intact, aucun refus de `taste`, contraste, 390 px, 3 polices et 3 teintes.
- XD4-refonte-actions-generees : refonte où les actions sont générées par le script (un grep les rate), `show(id)` gardé, contraste sur 4 écrans.
- XD5-widget-etats-extremes : vide, chargement, erreur annoncée, 12 entrées, nom de 85 signes, état dit par un mot.
- XD6-tableau-dense-mobile : 8 colonnes sur 390 px sans rien masquer, nombres à droite à 1280, lignes de 44 px, `scope=col`.

Les ids de design commencent par `XD` pour ne pas entrer dans les tests historiques des `D*` (liste figée de 17).

## Biais restant (à écrire dans le tableau de résultats)

1. Difficulté non mesurée : aucune tâche n'a tourné. Elle peut rester saturée en nu ou être impossible. Décider après le premier run, sur les deux bras, pas avant.
2. Choix des thèmes informé au niveau famille : j'ai lu quelles familles saturaient (`c9-essai.md`) et durci ces familles (liens, preuve, nettoyage, review, mobile). Aucune tâche n'a été réglée sur un résultat, mais le choix des sujets ne l'ignore pas.
3. Même auteur, même source : tâches nées des mêmes ratés que les règles. Le bras stack garde un avantage par construction ; seules les variantes cachées (6 sur 20) mesurent la généralisation.
4. Vérificateurs textuels : les tâches de revue jugent le message par regex (citation du défaut, faux positif sur un leurre par mot de défaut dans la phrase). Une bonne revue formulée autrement peut être refusée, un message creux peut passer. Les `bon2` couvrent une reformulation, pas toutes.
5. Seuils choisis à la main (90 mots, 44 px, 4,5:1, 40 % de déclarations changées) : écrits avant tout run, à ne pas bouger après.
6. Design : seuls les critères mesurables sont notés (contraste, rognage, présence, diversité). Le beau n'est pas mesuré ici ; le juge par paires reste à calibrer.
7. Non couvert : le « stack » peut gagner sur ces tâches en lisant ses fiches et en vérifiant ses rendus, ce que nu ne fait pas : c'est l'effet voulu, mais il coûte beaucoup plus de tokens (voir `c9-essai.md`).
