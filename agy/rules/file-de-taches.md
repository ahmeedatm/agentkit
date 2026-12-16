---
trigger: always_on
---
# Liste de tâches

Toute demande qui utilise un outil a au moins une tâche, même en une seule étape. La liste de tâches native de
Claude Code (une liste par session) est tenue à jour pendant tout le travail, quel qu'il soit.
L'IDE l'affiche, avec un compteur `[k/N]` posé par le hook `rappel-taches` (voir la règle du canal).
Une réponse sans aucun outil n'a pas de tâche.

## Outils

- `TaskCreate` (subject à l'impératif, description), une tâche par étape vérifiable.
- `TaskUpdate` : `in_progress` en commençant une tâche, `completed` quand elle est finie et vérifiée.
- Outils différés : les charger d'abord avec `ToolSearch` (`select:TaskCreate,TaskUpdate`).
- Absents même après `ToolSearch` : le hook `activer-taches-natives` les active à la session suivante ; tenir
  la liste dans le message en attendant (le hook `exiger-taches` laisse passer au bout de 10 refus).

## Règles

- Créer la liste avant le premier outil, hors `ToolSearch`, `Skill` et `AskUserQuestion`. Le hook `exiger-taches`
  (PreToolUse) refuse tout autre appel tant que la demande n'a pas de tâche : une tâche ouverte, ou créée ou
  modifiée depuis le dernier message de l'utilisateur. Refusé : `ToolSearch` `select:TaskCreate,TaskUpdate`,
  `TaskCreate`, première tâche en `in_progress`, puis relancer l'appel.
- Les étapes se comptent sur toute la demande, faites comprises : rappel `[taches]` reçu en cours de route, créer
  la liste tout de suite et passer en `completed` les étapes déjà faites.
- Tenir la liste à jour : `TaskUpdate` dès qu'une étape change d'état. Une liste ouverte qui ne bouge pas pendant
  une douzaine d'appels d'outil déclenche un rappel `[taches]` (non bloquant).
- Remarque de l'utilisateur en cours de travail : `TaskCreate`, et répondre « ajoutée en position n ».
  Si elle invalide la tâche en cours, la traiter d'abord.
- Ne pas s'arrêter tant que la liste a des tâches ouvertes (le hook Stop bloque l'arrêt une fois).
- Tâche bloquée (accès, 2FA, décision de l'utilisateur) : `TaskUpdate` avec `metadata: {"bloque": "raison"}`.
  Elle ressort en ligne `⚠️` dans le compte-rendu, jamais passée en `completed`.
- Sortie d'un hook `[taches]` qui demande une action sur le fil : voir la règle du canal.
- Tâche devenue inutile : `TaskUpdate` `deleted`.

## Granularité

Une tâche = un seul résultat vérifiable, un verbe, quelques minutes de travail. La livraison se découpe : tests,
relecture, commit et push font une sous-étape chacun. Le hook `exiger-taches` refuse un titre de 3 actions ou plus
(un titre renvoyé à l'identique passe au 2e essai).

- Avant : « Corrections, tests, captures après, avis, commit et push » (6 actions, une seule ligne en cours).
- Après : « 3. Corriger la Veille », puis « 3.1 Corriger les écarts », « 3.2 Lancer les tests »,
  « 3.3 Capturer l'après », « 3.4 Commiter et pousser ».

## Exemptés

Sous-agents, et sessions sans interface (`claude -p`, SDK : entrypoint `sdk-*`) dont la liste d'outils est
restreinte : le hook les laisse passer. Les bots et sessions interactives lancés par d'autres sessions
(tout entrypoint autre que `sdk-*`) sont soumis à la règle comme les autres.

## Coupe-circuit

`export AGENTKIT_TACHES_LIBRE=1` avant de lancer la session, ou `touch ~/.local/state/asif/taches/libre`
(le supprimer pour réactiver) : le hook laisse tout passer.

## Panneau et sous-étapes

- Le panneau de tâches (à droite de la conversation, `/taches` le rouvre) range une sous-étape sous sa tâche par son
  numéro : « 2. Migrer » puis « 2.1 Écrire le script », « 2.2 Le tester ».
- Le temps actif et les tokens vont à la tâche passée en `in_progress`. Une tâche jamais passée en `in_progress` n'a ni
  temps ni tokens : ce qui est fait en dehors va sur la ligne « Hors tâche ».
