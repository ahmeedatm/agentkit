---
a-la-demande: Avant d'ouvrir une page, un fichier à remplir ou une capture (jamais open, Firefox, --web)
---
# Navigateur : toujours celui de l'IDE

Toute page à ouvrir pour l'utilisateur ou pour Claude s'ouvre dans le navigateur intégré de l'IDE où
tourne la session, jamais dans Firefox ni un autre navigateur du Mac. Le canal (injecté au démarrage, règle `canal/`) dit comment.

- Ouvrir une page : `${CLAUDE_PLUGIN_ROOT}/bin/ide ouvrir <url>`. Le pilotage (naviguer, snapshot, clic,
  capture) et l'attente d'UI sont dans la règle du canal.
- Jamais `open <url>`, `open -a Firefox`, ni une commande qui lance le navigateur par défaut
  (`gh … --web`, `npm run dev -- --open`, serveur qui ouvre un onglet) : récupérer l'URL et la passer à `ide ouvrir`.
- Fichier à remplir par l'utilisateur : l'ouvrir dans un terminal de l'IDE (voir le canal), jamais `open -e`.
- Placement : en arrière-plan, à côté de ce que l'utilisateur regarde. Jamais de découpage ni de prise de focus.
- Si `ide ouvrir` rend le code 3 : suivre le message (l'outil du canal remplace la commande).

Pourquoi : l'utilisateur veut voir la page dans la fenêtre où il suit l'agent, pas dans un autre navigateur.

Vérifier une page : un snapshot texte ou une évaluation de script. `Read` d'une capture PNG seulement pour juger le visuel (~500 ko de contexte chacune).

Exception : un raccourci du Dock (app lancée par l'utilisateur) ouvre une fenêtre à part (`open -na "Google Chrome" --args --app=<url>`),
jamais un onglet de l'IDE.
