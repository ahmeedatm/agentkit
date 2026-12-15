---
trigger: always_on
---
# File de tâches

Tout travail de plus de 2 étapes est tenu dans une file avec la commande `taches` (une file par session).

## Commandes

- `taches ajoute "texte" [--tete]`, `taches fait <n>`, `taches bloque <n> "raison"`, `taches voir`, `taches vide`.
- La tâche en cours est la première ouverte. Chaque commande affiche la file et un compteur `[3/7] tâche en cours`.
- Sous Orca, le compteur s'affiche sur la carte du worktree.

## Règles

- Remarque de l'utilisateur en cours de travail : si elle invalide la tâche en cours, `taches ajoute --tete` ;
  sinon `taches ajoute` (fin de file) et répondre « ajoutée en position n ».
- Ne pas s'arrêter tant que la file a des tâches ouvertes (le hook Stop bloque l'arrêt une fois).
- Tâche bloquée (accès, 2FA, décision de l'utilisateur) : `taches bloque <n> "raison"`. Elle ressort en ligne `⚠️`
  dans le compte-rendu, jamais cochée faite.
- Sortie qui finit par `T3: préfixe du titre du fil = "[k/N]"` : outil MCP `t3_thread_update` (rename), titre =
  ce préfixe suivi du sujet du fil, sans l'ancien préfixe. Préfixe vide : retirer le préfixe.
- Travail fini : `taches vide`.
