---
name: cadrer
description: >-
  Use at the start of every concrete task in any project (feature, change, bug
  to fix, e.g. "ajoute…", "je veux que…", "corrige…", "fais en sorte que…"),
  before writing code or a plan. Reads the code first, rates the task from level
  0 (trivial and clear) to 3 (complex or vague), then always loads the
  conception skill with that level - the simpler the task, the fewer questions,
  the more complex, the more questions, all through AskUserQuestion. Ends with a
  3-5 line recap and "Je pars là-dessus ?" (or the approved design document at
  level 3). After his go, no more questions until the result.
---
# /asif:cadrer : cadrer une tâche avant de la faire

Repris de l'étape « Cadrage » d'une règle d'autonomie, généralisé à tous les projets.
Depuis le 2026-10-31, les questions sont posées par le skill `asif:conception`, dosées selon le niveau.

## Porte dure

Pas de code, pas de plan, pas de fichier modifié avant le « go » de l'utilisateur sur le récap. Lire, chercher et
lancer des commandes en lecture seule reste permis.

## 1. Lire avant de demander (sans poser de question)

- CLAUDE.md du dépôt, `git log --oneline -15`, le code et les tests que la tâche touche, la doc du sujet.
- Ce qui existe déjà : helper, écran, route, issue ou PR ouverte, projet open source.
- Tout ce que le code ou la doc tranche déjà ne devient jamais une question.

Nouvelle appli, nouveau produit, cahier des charges en vrac ou grosse fonctionnalité avec des écrans :
ce n'est pas une tâche pour cadrer, charger le skill `asif:projet` (la chaîne de l'idée à la livraison).

## 2. Noter le niveau, puis lancer `asif:conception`

Deux mesures : **clarté** (ce qui manque encore pour savoir quoi construire) et **complexité** (fichiers
et systèmes touchés, choix d'architecture, action difficile à défaire). Le niveau suit la plus haute
des deux.

| Niveau | Exemple | Questions |
|--------|---------|-----------|
| 0 trivial et clair | renommer un libellé, changer une valeur, bug à la cause évidente | aucune, seulement le récap |
| 1 simple | petit ajout sur 1-2 fichiers, un choix ouvert | 1 salve, 1 ou 2 questions |
| 2 moyen | plusieurs fichiers ou écrans, cas limites à trancher, plusieurs choix ouverts | 2 à 4 salves, un « C'est juste ? » |
| 3 complexe ou flou | nouveau projet, architecture, plusieurs systèmes, idée encore floue | `asif:conception` en entier : crible si flou, document de design |

Dans le doute entre deux niveaux, prendre le plus bas : `asif:conception` monte d'un niveau si une réponse
révèle plus de complexité.

Puis charger le skill `asif:conception` avec l'outil Skill, `args` : `niveau <N> : <la tâche en une phrase>`.
Il pose les questions selon le niveau, toutes par `AskUserQuestion`.

## 3. Récap et feu vert

Niveaux 0 à 2 : quand `asif:conception` a fini ses salves, dernière question, toujours par `AskUserQuestion` :
le récap en 3 à 5 lignes, puis « Je pars là-dessus ? ».

- ce qui sera fait ;
- ce qui est hors sujet ;
- comment le tester (geste, commande, écran) ;
- un choix structurant pris par défaut, s'il y en a un ;
- le niveau retenu, pour que l'utilisateur puisse le corriger.

Options : « Oui, vas-y (Recommandé) », « Non, je corrige » et « Pose-moi plus de questions » (monte d'un
niveau, relance `asif:conception` sur ce qui reste flou). Une correction relance une salve courte sur le seul
point corrigé, puis un nouveau récap.

Niveau 3 : le récap est le document de design, et son « On part là-dessus ? » vaut le go.

## 4. Après le go

- Plus aucune question jusqu'au résultat vérifié (`autonomie.md`). Un choix imprévu en route : le défaut le
  plus simple, écrit dans la description de la PR ou dans le compte-rendu.
- S'arrêter seulement pour une action irréversible non autorisée ou un accès impossible.
- Aiguillage selon `agents.md` : worktree, tests, workflow `asif:livrer` pour 3 fichiers ou plus, relecture
  avant de fusionner ; niveau 3 : agent `asif:planner` d'abord.
- Un retour de l'utilisateur sur le résultat : le traiter sur la même branche sans redemander. Nouvelle salve
  seulement si le retour change le besoin.
