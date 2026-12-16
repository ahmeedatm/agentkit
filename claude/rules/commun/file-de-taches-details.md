---
a-la-demande: Panneau /taches, temps et tokens par tâche, exemptés, coupe-circuit des hooks de tâches
---
# Liste de tâches : détails

## Exemptés

Sous-agents, et sessions sans interface (`claude -p`, SDK : entrypoint `sdk-*`) dont la liste d'outils est restreinte : le hook les laisse passer. Les bots et sessions interactives lancés par d'autres sessions (tout entrypoint autre que `sdk-*`) sont soumis à la règle comme les autres.

## Coupe-circuit

`export AGENTKIT_TACHES_LIBRE=1` avant de lancer la session, ou `touch ~/.local/state/agentkit/taches/libre` (le supprimer pour réactiver) : le hook laisse tout passer.

## Panneau et sous-étapes

- Le panneau de tâches (à droite de la conversation, `/taches` le rouvre) range une sous-étape sous sa tâche par son numéro : « 2. Migrer » puis « 2.1 Écrire le script », « 2.2 Le tester ».
- Le temps actif et les tokens vont à la tâche passée en `in_progress`. Une tâche jamais passée en `in_progress` n'a ni temps ni tokens : ce qui est fait en dehors va sur la ligne « Hors tâche ».
