# Canal terminal

Aucun IDE détecté : terminal nu, cron ou autre outil.

| Verbe | Commande |
|---|---|
| session | `bin/ide session` crée le worktree par git, rend son chemin et le code 3 : ouvrir une session dedans |
| ouvrir | `bin/ide ouvrir <url>` (`open` sur Mac, `xdg-open` ailleurs) |
| piloter | pas de navigateur intégré : Playwright seulement si la tâche le demande |
| attendre | `scripts/wait-until.sh` |
| état de la carte | aucune carte : `bin/ide etat` l'annonce, code 0 |
| ranger | `bin/ide ranger <chemin>` (suppression différée, jamais le worktree courant) |

## Pièges

- Code 3 de `ide session` : le worktree existe, ce n'est pas un échec de création.
- Le navigateur par défaut s'ouvre ici : c'est normal hors IDE.
