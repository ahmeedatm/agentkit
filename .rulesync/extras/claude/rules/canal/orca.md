# Canal Orca

Session ouverte dans l'IDE Orca (`ORCA_*`). Verbe neutre → commande. Doute sur un nom : `orca <cmd> --help`. Skill `agentkit:orca-cli`.

| Verbe | Commande |
|---|---|
| session | `bin/ide session` : worktree créé par git, puis `orca agent launch --worktree path:<chemin> --agent claude --prompt <brief> --json` |
| ouvrir | `orca tab create --url <url> --worktree active` (jamais `--split` ni `--focus`) |
| piloter | `orca goto`, `orca snapshot`, `orca screenshot`, `orca eval`, `orca click --element <ref>` ; fermer : `orca tab close --page <id>` (`browserPageId` de `tab create --json`) ou `--index <n>` lu dans `orca tab list --worktree all` |
| attendre l'UI | `orca wait --text\|--selector\|--fn` |
| état de la carte | `orca worktree set --worktree active --comment "<texte>" [--workspace-status in-progress\|in-review\|completed] --json` (via `bin/ide etat`) |
| ranger | `bin/ide ranger <chemin>` (suppression différée) ; ou `orca worktree rm --worktree path:<chemin> --json` ; lister : `orca worktree list --repo path:<repo> --json` ; où suis-je : `orca worktree current --json` |
| fichier à remplir | `orca terminal create --worktree active --title <nom> --command "nano <f>"`, jamais `open -e` |
| parler à une session | voir Pièges |

## Pièges

- Une session lancée en chat ne reçoit pas `orca terminal send` (`terminal_handle_stale`) : `ListAgents` puis `SendMessage` avec son nom. Autre terminal ciblé par `--surface`.
- Un worktree créé avec `--reference <clé>` devient la session détectée du ticket.
- Fichiers non versionnés : Orca copie ou lie ceux que l'`orca.yaml` local déclare (`symlinkPaths`, `worktree.sharedDirectories`).
- Une session se rattache au worktree où elle a démarré : ne jamais créer de worktree depuis elle, passer par `bin/ide session`.
- Automatisations : `orca automations list|create|run` (pluriel). Orchestration : skill `orchestration`. Fenêtre : `agentkit:orca-cli` (guide `computer.md`).
- Page de clés : jamais `orca snapshot` entier.
- Pas de `--split` ni `--focus` : l'onglet s'ouvrirait devant celui que l'utilisateur regarde.

## File de tâches

- Le compteur `[k/N]` de la liste de tâches native s'affiche sur la carte du worktree (hook `rappel-taches`).
