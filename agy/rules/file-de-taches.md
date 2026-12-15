---
trigger: always_on
---
# File de tâches

Tout travail de plus de 2 étapes est tenu dans une file avec la commande `taches` (une file par session).

## Commandes

- `taches ajoute "texte" [--tete]`, `taches fait <n>`, `taches bloque <n> "raison"`, `taches voir`, `taches vide`.
- La tâche en cours est la première ouverte. Chaque commande affiche la file et un compteur `[3/7] tâche en cours`.
- Si le canal a une carte (règle du canal), le compteur s'y affiche.

## Règles

- Remarque de l'utilisateur en cours de travail : si elle invalide la tâche en cours, `taches ajoute --tete` ;
  sinon `taches ajoute` (fin de file) et répondre « ajoutée en position n ».
- Ne pas s'arrêter tant que la file a des tâches ouvertes (le hook Stop bloque l'arrêt une fois).
- Créer la file avant le premier outil. Les étapes se comptent sur toute la demande, faites comprises :
  rappel `[taches]` reçu en cours de route, la créer tout de suite et cocher les étapes déjà faites.
- Tâche bloquée (accès, 2FA, décision de l'utilisateur) : `taches bloque <n> "raison"`. Elle ressort en ligne `⚠️`
  dans le compte-rendu, jamais cochée faite.
- Sortie de `taches` qui demande une action sur le fil : voir la règle du canal.
- Travail fini : `taches vide`.
