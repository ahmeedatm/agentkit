# Rapport de génération

Généré par `tools/generer.py` : ne pas éditer. Une fonction absente d'une CLI est sautée, jamais bloquante.

| Fonction | CLI | Statut | Raison |
|---|---|---|---|
| 2 workflows | agy | sautée | les workflows sont propres à Claude Code |
| 1 styles de sortie | agy | sautée | le style de sortie est propre à Claude Code |
| 20 scripts de hooks | agy | sautée | installés par `bin/installer.py` via `agentkit-hook-bridge` |
| skills imbriquées (`SKILL.md` de sous-dossier) | agy | sautée | rulesync ne lit que `skills/<nom>/SKILL.md` |
| 2 workflows | opencode | sautée | les workflows sont propres à Claude Code |
| 1 styles de sortie | opencode | sautée | le style de sortie est propre à Claude Code |
| 20 scripts de hooks | opencode | sautée | installés par `bin/installer.py` via `agentkit-hook-bridge` |
| skills imbriquées (`SKILL.md` de sous-dossier) | opencode | sautée | rulesync ne lit que `skills/<nom>/SKILL.md` |
| 2 workflows | codex | sautée | les workflows sont propres à Claude Code |
| 1 styles de sortie | codex | sautée | le style de sortie est propre à Claude Code |
| 20 scripts de hooks | codex | sautée | installés par `bin/installer.py` via `agentkit-hook-bridge` |
| skills imbriquées (`SKILL.md` de sous-dossier) | codex | sautée | rulesync ne lit que `skills/<nom>/SKILL.md` |
| `tools:` et `color:` des agents | agy, opencode, codex | perdus | champs propres à Claude Code |
| tout | Claude Code | aucun écart | copie fidèle de `.rulesync/` |

Fichiers générés : agy 127, opencode 128, codex 111.
