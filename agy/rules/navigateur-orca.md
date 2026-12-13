---
trigger: always_on
---
# Navigateur : toujours celui d'Orca

Sous Orca (`ORCA_CLI_COMMAND` défini), toute page à ouvrir pour l'utilisateur ou pour Claude s'ouvre dans le
navigateur intégré d'Orca, jamais dans Firefox ni un autre navigateur du Mac.

- Ouvrir une page : `orca tab create --url <url> --worktree active`, puis `orca goto`, `orca snapshot`,
  `orca screenshot` pour la piloter (skill `asif:orca-cli`).
- Jamais `open <url>`, `open -a Firefox`, ni une commande qui lance le navigateur par défaut
  (`gh … --web`, `npm run dev -- --open`, serveur qui ouvre un onglet) : récupérer l'URL et l'ouvrir
  avec `orca tab create`.
- Fichier à remplir par l'utilisateur : `orca terminal create --worktree active --title <nom> --command "nano <f>"`, jamais `open -e`.
- Placement : nouvel onglet à côté, en arrière-plan. Jamais `--split` ni `--focus` (l'onglet s'ouvre
  derrière celui que l'utilisateur regarde).
- Hors Orca (pas de `ORCA_CLI_COMMAND`), la règle ne s'applique pas.

Pourquoi : l'utilisateur veut voir la page dans la fenêtre où il suit l'agent, pas dans un autre navigateur.

Automatisations : `orca automations list|create|run` (pluriel). Doute sur un nom de commande → `orca <cmd> --help`.
Syntaxe : `orca click --element <ref>` ; `orca tab close --page <id>` (`browserPageId` rendu par `orca tab create --json`), ou `--index <n>` lu dans `orca tab list --worktree all`.
Vérifier une page : `orca snapshot` (texte) ou `orca eval`. `Read` d'une capture PNG seulement pour juger le visuel (~500 ko de contexte chacune).

Exception : un raccourci du Dock (app lancée par l'utilisateur) ouvre une fenêtre à part (`open -na "Google Chrome" --args --app=<url>`),
jamais un onglet Orca.
