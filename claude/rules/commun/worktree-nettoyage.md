---
a-la-demande: Avant de ranger ou supprimer des worktrees : classement sûr, ide ranger, worktree de la session
---
# Nettoyage régulier des worktrees dont le travail est fini

Passe périodique : au début ou à la fin d'une session de travail, ou dès qu'une branche est mergée ou poussée.

1. **Rafraîchir** : `git -C <repo> fetch --prune` avant de conclure quoi que ce soit (une ref périmée fabrique un faux « non mergé »).
2. **Lister** : `git -C <repo> worktree list`.
3. **Classer chaque worktree** : supprimable seulement si TOUTES ces conditions : propre (`git status --porcelain` vide) ET (mergé dans `origin/master` : `git rev-list --count origin/master..<branche>` = 0, OU poussé et à jour : upstream existe, `ahead` = 0).
4. **Supprimer les sûrs** : `${CLAUDE_PLUGIN_ROOT}/bin/ide ranger <chemin>` (pas `git worktree remove` : l'IDE garderait une carte fantôme), puis `git -C <repo> worktree prune`. Les worktrees gérés par l'IDE lui-même sont laissés à l'IDE.
5. **Jamais le worktree où tourne la session qui fait la passe** : il se range à une passe suivante, ou quand l'utilisateur dit que c'est bon, avec `ide ranger <chemin>` (suppression différée). Fin de tâche : compte-rendu, puis `ide etat … --statut completed`.
6. **NE JAMAIS supprimer** un worktree avec des commits non poussés ET non mergés (perte définitive) ni des modifs non commitées : le signaler et laisser l'utilisateur trancher.

Avant toute suppression en lot, montrer le classement (sûrs / à conserver, et à part les worktrees dont la session est peut-être encore ouverte : l'utilisateur lui parle peut-être encore) et demander confirmation : action difficilement réversible.
