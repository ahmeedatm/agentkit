---
name: research
description: >-
  Use for a deep multi-source research ("fais une recherche sur", compare libs,
  veille, what science says for working with AI). Plan approved first, parallel
  searchers (papers, GitHub, forums, blogs), verified citations, note saved to
  the vault.
---
# Recherche : papiers, GitHub, forums et blogs, sourcés et rangés

Adapté de `deep-research` (Anthropic). Même idée : un coordinateur, des chercheurs en parallèle, une
synthèse. En plus : un chercheur par type de source, un plan validé, un vérificateur de citations,
un rangement dans le vault.

Tu es le coordinateur : tu planifies, tu synthétises, tu ranges. Tu ne cherches pas toi-même.
Chercheurs et vérificateur : agent `agentkit:researcher` (Haiku), jamais `general-purpose`.

## 0. Existant

```bash
grep -ril "<mot-clé du sujet>" ${AGENTKIT_VAULT:-~/Vault}/recherches/ 2>/dev/null
```

Une note proche existe : la lire, le dire à l'utilisateur, partir d'elle (ne chercher que ce qui manque ou a
vieilli). Dossier absent : le créer au rangement.

## 1. Plan (rien ne se cherche avant le oui)

1. Reformuler la question en une phrase. Une ambiguïté qui change la recherche : la poser.
2. 3 à 6 sous-questions, indépendantes.
3. Par sous-question : les sources visées. Chercheurs : 3 à 4 en taille moyenne, un par type utile.

| Source | Guide | Pour quoi |
|---|---|---|
| papiers | `sources/papiers.md` | ce que la recherche établit |
| GitHub | `sources/github.md` | outils existants, usage réel, issues |
| forums | `sources/forums.md` | retours d'usage, désaccords |
| blogs | `sources/blogs.md` | mesures d'ingénierie, état de l'art |

4. Dire le coût : N chercheurs Haiku + 1 vérificateur + la synthèse de la session, durée estimée.
5. `AskUserQuestion` : « On lance ? » avec « Oui » et « Je corrige ». Le plan se montre en texte juste avant.

Pas de `oui` : on ne lance rien.

## 2. Chercheurs en parallèle

Un seul message, un appel `Agent` par source (`subagent_type: agentkit:researcher`). Attendre tous les retours avant la synthèse.
Chaque brief contient, recopié pas résumé :

- la ou les sous-questions de cette source, le contexte et les bornes (période, langue) ;
- le contenu du guide `sources/<source>.md` (le lire et l'inclure : l'agent ne le lit pas seul) ;
- le format de retour : par fait, URL lue + extrait mot pour mot + date.

Un chercheur rend « source injoignable » : le noter pour la synthèse, ne pas relancer en boucle.
Un trou critique : une seule vague de chercheurs en plus, pas deux.

## 3. Synthèse (toi, pas un sous-agent)

Tu as déjà les retours : les passer à un autre agent ferait perdre du détail. Écrire :

- une section par sous-question, chaque affirmation suivie de son lien `[nom court](url)` tiré d'un fait reçu ;
- les désaccords entre sources, dits clairement (qui dit quoi, avec quelle preuve) ;
- la force de la preuve : mesure publiée, préprint, opinion de forum ;
- ce qui manque : sous-questions sans fait, sources injoignables.

Aucune affirmation sans fait derrière. Aucun lien deviné.

## 4. Vérification (agent neuf)

Un nouvel appel `Agent` (`agentkit:researcher`), sans l'historique de la recherche. Brief : `sources/verificateur.md`
plus le brouillon et la liste des faits. Sur sa réponse :

- `introuvable` : le fait est retiré, ou re-sourcé avec une page lue ;
- `sans source` : l'affirmation est sourcée ou retirée ;
- le rapport garde deux listes : sources citées, sources lues.

## 5. Rangement dans le vault

Fichier `${AGENTKIT_VAULT:-~/Vault}/recherches/AAAA-MM-JJ-<sujet>.md`. Dossier neuf : y poser `_theme.md`
(`pro: true`, `description:` d'une ligne) comme `outils-dev/_theme.md`. L'index du vault reprend la
note seul grâce à `description:`.

```markdown
---
date: AAAA-MM-JJ
tags: [recherche, <sujet>, <sources utilisées>]
status: actif
description: "<une ligne : la question et la réponse clé>"
---

# <Titre de la recherche>

## Question
<la question en une phrase, bornes>

## Réponse courte
<3 à 5 lignes, ce qu'il faut retenir>

## <sous-question 1>
<affirmations avec liens>

## Désaccords
## Sources manquantes
<injoignables, sous-questions sans fait>

## Sources lues
## Sources citées
```

Montrer à l'utilisateur le chemin et la « Réponse courte ». Recherche abandonnée avant la vérification : rien dans le vault.

## 6. Travail avec Claude : expérience

Le sujet porte sur la façon de travailler avec Claude (règles, prompts, config, agents) : proposer
1 à 3 expériences tirées des principes sourcés et suivre `experience.md`. Rien ne s'applique sans le
vote de l'utilisateur. Autres sujets (choix de lib, veille) : pas d'expérience.

## Garde-fous

- Rien ne se cherche avant le `oui` du plan.
- Pas de clé payante (Tavily, Exa, Firecrawl), pas d'appel réel à une API payante.
- Une source bloquée se dit en une ligne ; ne pas la contourner.
- Avant de rendre la main : `TaskStop` sur tout agent encore vivant.
