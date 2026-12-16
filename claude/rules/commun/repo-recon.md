---
a-la-demande: Avant d'écrire ou de planifier du code : fetch, voisinage, doublons, conventions
---
# Repo-first reconnaissance (anti-code-à-l'aveugle)

> Règle partagée par tous les agents qui **écrivent** ou **auditent** du code.
> Objectif : ne jamais produire du code/config sans avoir d'abord lu ce qui existe déjà dans le repo courant.

## Principe

Le repo est la source de vérité du style, pas ta mémoire ni tes habitudes.
**Avant d'écrire une seule ligne**, tu inspectes ce qui existe et tu **réutilises** avant de créer.
Coder « à l'aveugle » (inventer un keyword/helper/pattern qui existe déjà, ou ignorer la convention locale) est une faute, pas un raccourci.

## Passe de reconnaissance (OBLIGATOIRE et BLOQUANTE)

Avant d'implémenter, dans le repo courant :

0. **Rafraîchir les refs** : `git fetch --prune` (puis `git pull` si tu lis le working tree) sur **chaque** repo que la tâche va lire, AVANT de conclure quoi que ce soit. Un repo cloné localement n'est PAS à jour par défaut : vérifier sur quelle branche il est (`git status -b`, `git branch --show-current`) et lire le contenu sur `origin/master`, jamais l'arbre de travail d'un checkout dont tu ne contrôles pas la branche : il peut être resté des semaines sur une branche `[gone]`. Vaut aussi (et surtout) pour la planification, le brainstorming et les analyses de blocages : une ref périmée fabrique de faux blocages et des branches « non mergées » qui le sont depuis longtemps. `--prune` est ce qui révèle qu'une branche a disparu du remote, donc qu'elle a été mergée. Lire un `origin/<branche>` sans avoir fetché n'est pas une vérification.
1. **Voisinage** : lire 1-2 fichiers du **même dossier/feature** que la cible pour capter le pattern local (structure, nommage, imports, style).
2. **Assets partagés** : repérer et lire les ressources mutualisées (helpers, ids centralisés, variables, fixtures, wordings) avant d'en réinventer.
3. **Doublon** : `grep`/recherche du nom (ou d'un synonyme) de ce que tu allais créer. **S'il existe déjà → réutiliser, jamais dupliquer.**
4. **Point d'entrée / conventions projet** : lire `README`, `CONTRIBUTING`, `.claude/rules/`, ou l'équivalent du repo pour les conventions non évidentes.
5. **PR ouvertes** : avant de coder une feature CI/release/infra : lister les PR ouvertes du projet ; un collègue l'a peut-être déjà.

Si la reco révèle un pattern existant, tu t'y conformes **même s'il diffère de ton style par défaut**. Divergence de style = seulement si l'existant est objectivement cassé, et alors tu le signales, tu ne l'imposes pas en silence.

## Lecture groupée (changement multi-fichiers)

- Lister d'abord tous les fichiers nécessaires (voisinage compris), les lire en un seul lot d'appels parallèles.
- Puis faire toutes les éditions, puis lancer les tests touchés une fois. Pas de boucle lire, éditer, relire, tester.

## Red flags (tu es en train de coder à l'aveugle)

| Pensée | Réalité |
|--------|---------|
| « Je sais comment on fait ça » | Le repo a peut-être sa propre convention. Lis-le. |
| « Je vais créer un helper pour ça » | Un équivalent existe sûrement déjà. Grep d'abord. |
| « Je hardcode l'identifiant, c'est plus rapide » | Il y a probablement un store centralisé. Cherche-le. |
| « Les inputs suffisent » | Les inputs disent QUOI, le repo dit COMMENT. Lis les deux. |
| « J'ai lu `origin/<branche>`, c'est à jour » | Pas sans `git fetch --prune`. Tu lis peut-être l'état d'il y a des semaines. |
| « Le repo est cloné en local, je lis le fichier » | Le checkout peut être sur une branche `[gone]`. `pull` de master, ou lis `origin/master:<fichier>`. |
| « C'est de la planif, pas du code, je peux lire vite » | C'est là que ça coûte le plus cher : un blocage inventé réoriente tout le design. |

## Le style d'écriture, chaque agent porte le sien

Cette règle couvre la **reconnaissance** (lire avant d'écrire) et la **réutilisation** (ne pas dupliquer).
Les conventions précises (nommage, chemins, commentaires) restent dans le prompt de chaque agent.
