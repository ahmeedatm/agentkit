---
trigger: always_on
---
# Isolation en worktree (anti-collision parallèle)

> Règle transverse. Toute tâche qui **écrit** dans un repo git se fait dans un worktree isolé,
> jamais directement dans le checkout principal partagé. Les worktrees sont créés par git, à un endroit
> neutre et unique (`<racine>/<dépôt>/<nom>`, la racine est celle de `ide session`) : n'importe quel IDE peut reprendre la session.

## Principe

Plusieurs tâches peuvent tourner en parallèle sur le même repo (toi, un collègue, un autre agent).
Travailler dans le checkout principal risque d'empiéter sur leur état (branche, fichiers non commités, index).
**Un worktree = une tâche = une branche.** Personne ne marche sur les pieds de personne.

## Avant d'écrire (OBLIGATOIRE)

1. **Où suis-je ?** `git rev-parse --git-dir` et `git rev-parse --git-common-dir`.
   - Différents → worktree lié, dédié : travailler sur place, n'en créer aucun autre.
   - Identiques → checkout principal : ne pas y écrire, passer la tâche à une nouvelle session (étape 2).
   - Pas un dépôt git (cron, dossier brut) → étape 2.
2. **Créer** (si besoin ; sauf si la règle du canal l'interdit, comme sous T3 : travailler sur place) : `~/.local/share/agentkit/bin/ide session --nom <nom> "<brief>"` (skill `agentkit:go`).
   Il crée le worktree par git sur la base du dépôt (`origin/HEAD`), puis lance l'agent dedans selon le canal.
   Ne pas créer de worktree dans la session courante : elle resterait rattachée au checkout principal.
   Puis s'arrêter et dire le worktree et l'agent créés.
   - Jamais `EnterWorktree`, ni `<repo>/.worktree/`, ni `.claude/worktrees/` : un seul emplacement, celui de `ide session`.
   - Session déjà ouverte par un IDE qui isole lui-même (worktree géré par l'IDE) : c'est un worktree lié, travailler sur place.
3. **Branche** : par défaut le nom du worktree. Avant le premier commit, la renommer selon la
   convention du repo.
4. **Fichiers non versionnés** : ceux que le repo déclare partagés (voir le canal)
   ou qui manquent : `ln -s <checkout-principal>/<p> <worktree>/<p>`.

Tout le travail (edits, tests, commits) se fait dans le worktree. Les sous-agents (`agentkit:implementer`,
`agentkit:debugger`) reçoivent son chemin absolu.

## Suivi sur la carte

Mettre à jour l'état du worktree aux étapes clés, sans en faire une action bloquante :

- `~/.local/share/agentkit/bin/ide etat "<état en une ligne>" [--statut in-progress|in-review|completed]` après repro, fix, test vert, blocage ;
- sans carte dans l'IDE, la commande l'annonce et ne fait rien (code 0) ;
- Ne jamais masquer la sortie d'erreur de `ide` : un code de sortie non nul se corrige ou se signale.

## Nettoyage régulier (worktrees dont le travail est fini)

Passe périodique : au début/fin d'une session de travail, ou dès qu'une branche est mergée/poussée.

1. **Rafraîchir** : `git -C <repo> fetch --prune` avant de conclure quoi que ce soit (une ref périmée fabrique un faux « non mergé »).
2. **Lister** : `git -C <repo> worktree list`.
3. **Classer chaque worktree** : supprimable seulement si TOUTES ces conditions :
   - propre (`git status --porcelain` vide) ;
   - ET (mergé dans `origin/master` : `git rev-list --count origin/master..<branche>` = 0) OU (poussé et à jour : upstream existe, `ahead` = 0).
4. **Supprimer les sûrs** : `~/.local/share/agentkit/bin/ide ranger <chemin>` (pas `git worktree remove` :
   l'IDE garderait une carte fantôme), puis `git -C <repo> worktree prune`. Les worktrees gérés par l'IDE lui-même sont laissés à l'IDE.
5. **Jamais le worktree où tourne la session qui fait la passe** : il se range à une passe suivante, ou
   quand l'utilisateur dit que c'est bon. Une session ne range jamais son propre worktree en fin de tâche :
   compte-rendu, puis `ide etat … --statut completed` ; il se range à la passe, ou sur le « c'est bon » de
   l'utilisateur avec `~/.local/share/agentkit/bin/ide ranger <chemin>` (suppression différée).
6. **NE JAMAIS supprimer** un worktree avec des commits non poussés ET non mergés (perte définitive) ni des modifs non commitées → le signaler et laisser l'utilisateur trancher.

Avant toute suppression en lot, montrer le classement (sûrs / à conserver, et à part les worktrees dont la
session est peut-être encore ouverte : l'utilisateur lui parle peut-être encore) et demander confirmation : c'est une action difficilement réversible.

Un worktree créé avec `--reference <ticket>` devient la session détectée du ticket : il fausse tout test de détection sur ce ticket.

## Exceptions

- Repo non-git, ou lecture seule (review, exploration, recon) → pas de worktree nécessaire.
- Correction triviale (<3 fichiers) que l'utilisateur demande explicitement de faire en place.
