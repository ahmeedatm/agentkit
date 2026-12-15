---
trigger: always_on
---
# Liste de tâches

Tout travail de plus de 2 étapes est tenu dans la liste de tâches native de Claude Code (une liste par session).
L'IDE l'affiche, avec un compteur `[k/N]` posé par le hook `rappel-taches` (voir la règle du canal).

## Outils

- `TaskCreate` (subject à l'impératif, description), une tâche par étape vérifiable.
- `TaskUpdate` : `in_progress` en commençant une tâche, `completed` quand elle est finie et vérifiée.
- Outils différés : les charger d'abord avec `ToolSearch` (`select:TaskCreate,TaskUpdate`).
- Absents même après `ToolSearch` : le hook `activer-taches-natives` les active à la session suivante ; tenir
  la liste dans le message en attendant.

## Règles

- Créer la liste avant le premier outil. Les étapes se comptent sur toute la demande, faites comprises :
  rappel `[taches]` reçu en cours de route, la créer tout de suite et passer en `completed` les étapes déjà faites.
- Remarque de l'utilisateur en cours de travail : `TaskCreate`, et répondre « ajoutée en position n ».
  Si elle invalide la tâche en cours, la traiter d'abord.
- Ne pas s'arrêter tant que la liste a des tâches ouvertes (le hook Stop bloque l'arrêt une fois).
- Tâche bloquée (accès, 2FA, décision de l'utilisateur) : `TaskUpdate` avec `metadata: {"bloque": "raison"}`.
  Elle ressort en ligne `⚠️` dans le compte-rendu, jamais passée en `completed`.
- Sortie d'un hook `[taches]` qui demande une action sur le fil : voir la règle du canal.
- Tâche devenue inutile : `TaskUpdate` `deleted`.
