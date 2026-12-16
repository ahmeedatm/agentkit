---
trigger: always_on
---
# Liste de tâches

Toute demande qui utilise un outil a au moins une tâche, même en une seule étape. La liste native de Claude Code (`TaskCreate`, `TaskUpdate`, une liste par session) est tenue à jour pendant tout le travail ; l'IDE affiche le compteur `[k/N]`. Une réponse sans outil n'a pas de tâche. Panneau `/taches`, exemptions, coupe-circuit : `file-de-taches-details.md`.

- Outils différés : `ToolSearch` `select:TaskCreate,TaskUpdate`. Absents même ainsi : tenir la liste dans le message (`activer-taches-natives` les active à la session suivante ; `exiger-taches` laisse passer au bout de 10 refus).
- Créer la liste avant le premier outil, hors `ToolSearch`, `Skill` et `AskUserQuestion` : le hook `exiger-taches` refuse tout autre appel tant que la demande n'a pas de tâche. Refusé : `ToolSearch`, `TaskCreate`, première tâche en `in_progress`, puis relancer l'appel.
- Les étapes se comptent sur toute la demande, faites comprises : au rappel `[taches]`, créer la liste et passer en `completed` ce qui est fait.
- `in_progress` en commençant, `completed` quand c'est fini et vérifié. Une liste ouverte qui ne bouge pas pendant ~12 appels déclenche un rappel `[taches]` (non bloquant).
- Remarque en cours de travail : `TaskCreate`, répondre « ajoutée en position n » ; si elle invalide la tâche en cours, la traiter d'abord.
- Ne pas s'arrêter tant que la liste a des tâches ouvertes (le hook Stop bloque l'arrêt une fois).
- Tâche bloquée (accès, 2FA, décision) : `metadata: {"bloque": "raison"}`, jamais `completed` : elle ressort en `⚠️` au compte-rendu. Tâche devenue inutile : `deleted`.

## Granularité

Une tâche = un résultat vérifiable, un verbe, quelques minutes. La livraison se découpe : tests, relecture, commit et push, une sous-étape chacun. Le hook refuse un titre de 3 actions ou plus (renvoyé à l'identique, il passe au 2e essai).
Titre : un verbe et son objet, 30 caractères au plus (largeur du panneau) ; le contexte va dans la description.
Avant : « Corrections, tests, avis, commit et push ». Après : « 3. Corriger », puis « 3.1 Corriger les écarts », « 3.2 Lancer les tests », « 3.3 Commiter et pousser ».
