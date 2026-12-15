---
trigger: always_on
---
# Sous-agents : spécialisés uniquement

Statut de mesure : non mesuré.

## Pas d'agent généraliste (CRITICAL)

`Explore`, `Plan` et `general-purpose` sont refusés dans `permissions.deny` des réglages de toutes les machines.
Toujours passer un `subagent_type` spécialisé, choisi sur la description de l'agent (`agentkit:code-scout` pour chercher,
`agentkit:planner`, `agentkit:implementer`, `agentkit:debugger`).

Une skill de plugin ou un workflow qui demande `general-purpose` : utiliser
`agentkit:implementer` pour une tâche d'écriture, `agentkit:code-scout` pour une recherche, `agentkit:planner` pour un plan.
Besoin d'un agent, d'une skill, d'un workflow ou d'une règle : étendre l'existant, sans le renommer ; rien ne colle → proposer d'en créer un.

## Modèle (CRITICAL)

Un sous-agent sans modèle fixé prend celui de la session (Opus ou plus cher).

- Tout appel à l'outil Agent passe `model` : `sonnet` par défaut, `haiku` pour chercher ou repérer
  (inventaire, grep large).
- Chaque agent de `~/.local/share/agentkit/agents/` et chaque workflow de `~/.local/share/agentkit/workflows/`
  fixe le sien (`haiku` pour chercher, `sonnet` pour le reste). Un nouvel agent ou
  workflow le fixe aussi.
- Jamais d'Opus ni de Fable pour un sous-agent, hérité compris, sauf demande explicite de l'utilisateur pour cette tâche.
  `fork` hérite du modèle de session : le réserver aux cas où le contexte complet est indispensable.

## Rôles routés vers agy et OpenCode (hook `guard-delegation.py`)

Dans une session que l'utilisateur pilote (Mac, `sf` installé), quatre agents ne se lancent plus tels quels : le hook refuse
l'appel et donne la commande. Le routeur `sf` choisit agy ou un modèle gratuit d'OpenCode (jamais Claude), pour user moins le quota Claude.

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

## Quand ne pas déléguer

- Trivial : une lecture, une ligne, une question, quelques appels d'outil dont la cible est connue.
- Jamais deux fois le même agent sur le même changement.
- Agents indépendants dans le MÊME message ; en séquence seulement si l'un attend l'autre.
- Un brief n'exclut jamais ce que l'utilisateur n'a pas écarté (ex. emplacement d'une UI). Cf. [[brief-no-unrequested-exclusions]].

## Skills : Claude les charge lui-même (CRITICAL)

Dès qu'une demande correspond à une skill, la charger avec l'outil Skill AVANT de répondre, sans la
nommer comme une commande à taper. L'aiguilleur Jev le rappelle à chaque message.

La liste des skills et leurs descriptions est déjà dans le contexte ; l'aiguilleur Jev lit le catalogue
`~/.local/share/agentkit/portes.json`. Ajouter une skill = une entrée dans ce catalogue. Précisions :

- `agentkit:reverse-engineer-anything` : par la CLI sans MCP par défaut (commande et `SDKROOT` dans le bloc « Local » de la
  skill). MCP `rea` (200+ outils) seulement pour une longue session d'appels enchaînés.
- `agentkit:security-audit` (Cloudflare) : chaque appel Task en `model: sonnet` ; sans budget donné
  par l'utilisateur, `budget: 20` agents ; profil `quick` sur un seul dossier tant qu'on ne l'a pas éprouvé.
- Outils propres au canal (IDE) : voir la règle `canal/` injectée au démarrage.

Les skills d'autres plugins (anthropic-skills…) suivent la même règle.
Le hook `~/.local/share/agentkit/hooks/skills-auto.sh` retire à chaque démarrage le verrou
`disable-model-invocation` que certains auteurs remettent en mise à jour.
