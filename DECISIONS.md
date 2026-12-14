# Choix du constructeur (défauts du plan)

- Historique : l'historique extrait garde 603 lignes qui nomment le vault, des machines, des IP et l'employeur, et 11 alertes gitleaks (faux secrets de tests). `git filter-repo --replace-text` abîmerait le HEAD. Repli du plan : le dépôt publié repart d'un **premier commit** (`tools/publier.sh`), l'historique reste dans dotfiles et dans la branche locale `integration`.
- `claude/` : copie fidèle, pas rulesync (jalon 0). `tools:` et `color:` des agents sont gardés.
- `hooks.json` : écrit à la main dans `extras/claude/hooks/` (22 commandes d'origine moins 3 perso, plus le lanceur de l'installeur). Pas de `hooks.jsonc` : les hooks des autres CLI passent par `asif-hook-bridge` (installeur).
- `banc/` : dans asif (évalue le plugin). `mesures/` et le script d'attente de PR du dépôt d'infra : dans asif-perso.
- `contexte.py` : l'hôte du contexte « boulot » vient de `$ASIF_HOTE_BOULOT` (vide dans asif) ; asif-perso porte `rules/perso`, `contexte-boulot.txt` et l'hôte.
- Catalogue de portes : les 4 portes perso (coach, voyage-planner, meilleur-prix, trier-etoiles) sont dans le `portes.json` d'asif-perso ; `jev aiguille` lit aussi `~/.local/share/asif-perso/portes.json` (ou `$JEV_PORTES_SUPPLEMENTS`).
- Chemin stable `~/.local/share/asif` : lien vers la racine du plugin installé (cache de Claude Code), recréé par l'installeur à chaque passage, plutôt que vers le clone de la marketplace (le cache contient tout ce que les appelants lisent : scripts, skills, bin). Windows : copie (`install.ps1`).
- Installeur : `claude/bin/installer.py` reprend `sync-config-cli` (génération sur la machine à partir des plugins actifs : asif, asif-perso, atm, qa) ; il pose le chemin stable. Les sorties commitées `agy/ opencode/ codex/` sont la référence pour qui n'a qu'asif. Les 4 HOME du NAS (`runuser`) et Codex : non vérifiés ici.
- Tests chezmoi non repris (`plugin-structure`, `plugin-hooks`, `chemins-agents`, `fumee.bats`, `helpers.bash`) : remplacés par `structure.bats`, `chemins.bats`, `parite-avant-apres.sh`.
- Licence : Apache-2.0 (choix de l'auteur), fichier LICENSE.
- Visuel parti dans tafat (2026-12-13) : skills `interface`, `video`, `technical-drawing`, agents `impeccable-*`, style `visuel`, règle `front-design`, garde `guard-schema-mots`, 3 portes. Les renvois d'asif deviennent `tafat:…`, formulés « si tafat est installé ». `jev` lit `~/.local/share/tafat/portes.json` comme celui d'asif-perso. `banc/` reste ici (ses tâches visuelles D*/XD* évaluent tafat : à déplacer plus tard), de même que les fixtures `skills/video` de `tests/references-courtes.bats`.
- Vidéo partie de tafat dans tugna (2026-12-14) : skill `video` (HyperFrames) ; `jev` lit aussi `~/.local/share/tugna/portes.json`. `technical-drawing` reste dans tafat.
