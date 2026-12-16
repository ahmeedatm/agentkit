---
trigger: always_on
---
# Isolation en worktree (anti-collision parallèle)

Toute tâche qui **écrit** dans un repo git se fait dans un worktree isolé, jamais dans le checkout principal partagé (d'autres tâches tournent en parallèle). Un worktree = une tâche = une branche, créé par git à un endroit neutre (`<racine>/<dépôt>/<nom>`, racine de `ide session`) : n'importe quel IDE reprend la session.

## Avant d'écrire (OBLIGATOIRE)

1. **Où suis-je ?** `git rev-parse --git-dir` et `git rev-parse --git-common-dir`.
   - Différents : worktree lié, dédié. Travailler sur place, n'en créer aucun autre.
   - Identiques : checkout principal. Ne pas y écrire, passer la tâche à une nouvelle session (étape 2).
   - Pas un dépôt git (cron, dossier brut) : étape 2.
2. **Créer** (sauf si la règle du canal l'interdit) : `~/.local/share/agentkit/bin/ide session --nom <nom> "<brief>"` (skill `agentkit:go`). Worktree créé par git sur `origin/HEAD`, agent lancé dedans selon le canal. Jamais depuis la session courante (elle resterait rattachée au checkout principal) : dire le worktree et l'agent créés, puis s'arrêter.
   - Jamais `EnterWorktree`, ni `<repo>/.worktree/`, ni `.claude/worktrees/` : un seul emplacement, celui de `ide session`.
   - Session ouverte par un IDE qui isole lui-même : worktree lié, travailler sur place.
3. **Branche** : par défaut le nom du worktree. Avant le premier commit, la renommer selon la convention du repo.
4. **Fichiers non versionnés** partagés (voir le canal) ou manquants : `ln -s <checkout-principal>/<p> <worktree>/<p>`.

Edits, tests et commits se font dans le worktree ; les sous-agents reçoivent son chemin absolu.

## Suivi sur la carte

`~/.local/share/agentkit/bin/ide etat "<état en une ligne>" [--statut in-progress|in-review|completed]` après repro, fix, test vert, blocage ; ne jamais masquer sa sortie d'erreur.

## Ranger (CRITICAL)

- Jamais le worktree où tourne la session : compte-rendu, puis `ide etat … --statut completed`. Il se range à la passe de nettoyage, ou sur le « c'est bon » de l'utilisateur (`ide ranger <chemin>`, suppression différée).
- Jamais un worktree avec des commits non poussés ET non mergés, ni des modifs non commitées : le signaler.
- Suppression en lot : montrer le classement, demander confirmation.
- Passe complète, classement, commandes : `worktree-nettoyage.md`.

Exceptions : repo non-git, lecture seule (review, exploration, recon), correction triviale (<3 fichiers) que l'utilisateur demande explicitement en place.
