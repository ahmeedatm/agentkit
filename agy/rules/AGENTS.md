---
trigger: always_on
---
# Sous-agents : spécialisés uniquement

## Pas d'agent généraliste (CRITICAL)

`Explore`, `Plan` et `general-purpose` sont refusés dans `permissions.deny`. Toujours un `subagent_type` spécialisé, choisi sur sa description (`agentkit:code-scout` pour chercher, `agentkit:planner`, `agentkit:implementer`, `agentkit:debugger`). Une skill ou un workflow qui demande `general-purpose` : `agentkit:implementer` pour écrire, `agentkit:code-scout` pour chercher, `agentkit:planner` pour un plan.
Besoin d'un agent, d'une skill, d'un workflow ou d'une règle : étendre l'existant sans le renommer ; rien ne colle : proposer d'en créer un.

## Modèle (CRITICAL)

Un sous-agent sans modèle fixé prend celui de la session (Opus ou plus cher).

- Tout appel à l'outil Agent passe `model` : `sonnet` par défaut, `haiku` pour chercher ou repérer (inventaire, grep large).
- Chaque agent de `~/.local/share/agentkit/agents/` et chaque workflow de `~/.local/share/agentkit/workflows/` fixe le sien ; un nouveau le fixe aussi.
- Jamais d'Opus ni de Fable pour un sous-agent, hérité compris, sauf demande explicite de l'utilisateur pour cette tâche. `fork` hérite du modèle de session : seulement si le contexte complet est indispensable.

## Délégation à agy et OpenCode

Le hook `guard-delegation.py` refuse `agentkit:code-scout`, `agentkit:implementer`, `agentkit:code-reviewer`, `agentkit:researcher` sur un poste piloté avec `sf` et donne la commande `sf deleguer` : au premier refus, `delegation-sf.md`.

## Quand ne pas déléguer

- Trivial : une lecture, une ligne, une question, quelques appels dont la cible est connue.
- Jamais deux fois le même agent sur le même changement. Indépendants : dans le MÊME message.
- Un brief n'exclut jamais ce que l'utilisateur n'a pas écarté (ex. emplacement d'une UI).

## Skills : Claude les charge lui-même (CRITICAL)

Dès qu'une demande correspond à une skill, la charger avec l'outil Skill AVANT de répondre, sans la nommer comme une commande à taper. L'aiguilleur Jev le rappelle à chaque message ; il lit le catalogue `~/.local/share/agentkit/portes.json` (ajouter une skill = une entrée). Les skills d'autres plugins suivent la même règle. Outils propres au canal (IDE) : règle `canal/`.
