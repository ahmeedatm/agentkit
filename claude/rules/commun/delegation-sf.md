---
a-la-demande: Au refus du hook guard-delegation, ou pour deliver et review : sf deleguer, preuve, REPLI
---
# Délégation à agy et OpenCode (hook `guard-delegation.py`)

Dans une session que l'utilisateur pilote (Mac, `sf` installé), quatre agents ne se lancent plus tels quels : le hook refuse l'appel et donne la commande. Le routeur `sf` choisit agy ou un modèle gratuit d'OpenCode (jamais Claude), pour user moins le quota Claude.

| Agent | Rôle `sf` |
|-------|-----------|
| `agentkit:code-scout` | `chercher` |
| `agentkit:implementer` | `ecrire` (worktree lié seulement) |
| `agentkit:code-reviewer` | `relire` (`--auteur google` si Gemini a écrit) |
| `agentkit:researcher` | `rechercher` |

1. Écrire le brief dans un fichier ; lancer `sf deleguer <rôle> --dossier <worktree> --brief <f>` avec `run_in_background`.
2. À la notification : une ligne dans le chat, le détail dans `rapport.md` (chemin dans la ligne).
3. Relancer soi-même la preuve (tests et diff pour `ecrire`, `grep` du fait clé pour `chercher`), puis `sf preuve <id> vert|rouge`.
4. Sortie `REPLI` (code 3) : relancer l'agent en `model: sonnet`. Le hook laisse passer cet appel une fois.

- Claude ne lance le sous-agent lui-même que sur `REPLI`. Jamais de jeton écrit à la main : le hook le recoupe avec le journal de `sf`.
- Jamais d'agent délégué sans preuve relancée. Une preuve rouge se corrige ou se refait par Claude, et se note.
- Hors du hook : `agentkit:debugger`, `agentkit:planner`, `agentkit:security-reviewer`, `fork`. Les agents de workflow contournent le hook (mesuré le 2026-12-12) : `agentkit:review` (3 angles `agentkit:code-reviewer`, cible `diff`) et `agentkit:deliver` (`agentkit:implementer`, revérification `agentkit:code-reviewer`) passent par `sf deleguer` via `scripts/sf_passeur.py` (un agent haiku lance la commande, 1 à 2 tours), et retombent sur l'agent Claude si `sf` est absent, `desactive` existe, REPLI ou preuve rouge ; `args.deleguer: false` coupe tout.
- Coupe-circuit : `touch ~/.sf/deleguer/desactive`. Le hook est aussi inactif sans `sf`, et hors session interactive (usine, agents délégués).
