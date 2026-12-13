---
trigger: always_on
---
# Isolation en worktree (anti-collision parallèle)

> Règle transverse. Toute tâche qui **écrit** dans un repo git se fait dans un worktree isolé,
> jamais directement dans le checkout principal partagé. Les worktrees sont gérés par **Orca**.

## Principe

Plusieurs tâches peuvent tourner en parallèle sur le même repo (toi, un collègue, un autre agent).
Travailler dans le checkout principal risque d'empiéter sur leur état (branche, fichiers non commités, index).
**Un worktree = une tâche = une branche.** Personne ne marche sur les pieds de personne.

## Avant d'écrire (OBLIGATOIRE)

1. **Où suis-je ?** `orca worktree current --json`.
   - Répond avec `isMainWorktree: false` → la session tourne déjà dans un worktree Orca dédié.
     Travailler sur place, n'en créer aucun autre.
   - Répond avec `isMainWorktree: true` → on est dans le checkout principal : ne pas y écrire, passer la
     tâche à une nouvelle session (étape 2).
   - Échoue (cron, terminal hors Orca, Orca fermé) → étape 2, repli hors Orca.
2. **Créer** (si besoin) :
   - Sous Orca (`ORCA_CLI_COMMAND` défini) : ne pas créer de worktree dans cette session. Orca rattache une session au worktree où elle a
     démarré, l'agent resterait affiché sous `main` pendant qu'il travaille ailleurs. Passation : skill `asif:go`
     (nouveau worktree sur `origin/master` par `orca worktree create --agent claude --prompt "<brief>"`,
     branche posée à la convention du repo). Puis s'arrêter et dire le worktree et l'agent créés.
   - Repli hors Orca : `git -C <repo> fetch --prune && git -C <repo> worktree add ~/orca/workspaces/<repo>/<tache> -b <branche> origin/master`.
     Même emplacement qu'Orca : le repo affiche les worktrees externes, il le verra.
   - Jamais `EnterWorktree`, ni `<repo>/.worktree/`, ni `.claude/worktrees/` : un seul emplacement, `~/orca/workspaces/<repo>/`.
3. **Branche** : Orca nomme la branche comme le worktree. Avant le premier commit, la renommer selon la
   convention du repo.
4. **Fichiers non versionnés** : Orca copie ou lie ceux que le repo déclare (`symlinkPaths`,
   `worktree.sharedDirectories` de l'`orca.yaml` local). Worktree créé par git ou chemin manquant →
   `ln -s <checkout-principal>/<p> <worktree>/<p>`.

Tout le travail (edits, tests, commits) se fait dans le worktree. Les sous-agents (`asif:implementer`,
`asif:debugger`) reçoivent son chemin absolu.

## Suivi sur la carte Orca

Mettre à jour la carte du worktree aux étapes clés, sans en faire une action bloquante :

- `orca worktree set --worktree active --comment "<état en une ligne>" --json` après repro, fix, test vert, blocage ;
- `--workspace-status in-progress | in-review | completed` ;
- `--reference <clé>` n'existe que sur `orca worktree create`, pas sur `set`.
- Ne jamais masquer la sortie d'erreur d'une commande `orca` : un code de sortie non nul se corrige ou se signale.

## Nettoyage régulier (worktrees dont le travail est fini)

Passe périodique : au début/fin d'une session de travail, ou dès qu'une branche est mergée/poussée.

1. **Rafraîchir** : `git -C <repo> fetch --prune` avant de conclure quoi que ce soit (une ref périmée fabrique un faux « non mergé »).
2. **Lister** : `orca worktree list --repo path:<repo> --json` (ou `git -C <repo> worktree list`).
3. **Classer chaque worktree** : supprimable seulement si TOUTES ces conditions :
   - propre (`git status --porcelain` vide) ;
   - ET (mergé dans `origin/master` : `git rev-list --count origin/master..<branche>` = 0) OU (poussé et à jour : upstream existe, `ahead` = 0).
4. **Supprimer les sûrs** : `orca worktree rm --worktree path:<chemin> --json` (pas `git worktree remove` :
   Orca garderait une carte fantôme), puis `git -C <repo> worktree prune`.
5. **Jamais le worktree où tourne la session qui fait la passe** : il se range à une passe suivante, ou
   quand l'utilisateur dit que c'est bon. Une session ne range jamais son propre worktree en fin de tâche :
   compte-rendu, puis `--workspace-status completed` ; il se range à la passe, ou sur le « c'est bon » de
   l'utilisateur avec `~/.local/share/asif/scripts/ranger-worktree.sh <chemin>` (suppression différée).
6. **NE JAMAIS supprimer** un worktree avec des commits non poussés ET non mergés (perte définitive) ni des modifs non commitées → le signaler et laisser l'utilisateur trancher.

Avant toute suppression en lot, montrer le classement (sûrs / à conserver, et à part les worktrees dont la
session est peut-être encore ouverte : l'utilisateur lui parle peut-être encore) et demander confirmation : c'est une action difficilement réversible.

Un worktree créé avec `--reference <ticket>` devient la session détectée du ticket : il fausse tout test de détection sur ce ticket.

## Exceptions

- Repo non-git, ou lecture seule (review, exploration, recon) → pas de worktree nécessaire.
- Correction triviale (<3 fichiers) que l'utilisateur demande explicitement de faire en place.
