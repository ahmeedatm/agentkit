---
name: project
description: >-
  Charger pour une nouvelle appli ou un nouveau produit, un cahier des charges
  en vrac, ou une grosse fonctionnalité avec des écrans. Mène la chaîne de
  l'idée à la livraison et reprend un projet à l'étape où il s'est arrêté.
---
# Projet : la chaîne de l'idée à l'appli livrée

Conçu avec l'utilisateur le 2026-11-26. Une seule chaîne, toujours dans le même ordre, avec des arrêts où
L'utilisateur tranche. Petite tâche dans un projet existant : pas ici, c'est `agentkit:scope`.

## Règles de la chaîne (CRITICAL)

- **L'utilisateur ne lit pas les documents** (`corrections.md`). Chaque arrêt se valide dans la discussion :
  un résumé court (150 à 250 mots, « ma supposition » marquée), puis des questions `AskUserQuestion`.
  Les documents existent pour Claude et les sous-agents.
- **Beaucoup de questions** : c'est en répondant que l'utilisateur cadre son idée. Salves jusqu'à pouvoir
  prédire ses trois réponses suivantes, dont une salve « et si… » qui le pousse au-delà de sa
  première idée (version 10 fois mieux, version la plus cool, ce qu'il ferait sans avoir à le justifier).
- **Une étape à la fois**, dans l'ordre. Passer à la suivante seulement après l'arrêt de l'étape.
- **Sauter une étape** : seulement en option proposée, jamais d'office. Projet sans écran (script,
  service du NAS) : proposer de sauter les étapes 3 à 6. Grosse fonctionnalité dans un projet existant :
  proposer de reprendre à l'étape utile (souvent 3) quand la direction du projet est déjà fixée
  (`DESIGN.md`, skill d'écran comme `ecran-design`).
- **Mémoire** : l'étape en cours se note dans la fiche du projet du vault,
  `${ASIF_VAULT:-~/Vault}/projets/<nom>.md`, section `## Chaîne` (étape, date, ce qui a été tranché en une
  ligne par décision), puis commit et push du vault. Pas de fiche : la créer (règles du `CLAUDE.md` du
  vault) dès l'étape 1. Au démarrage, lire cette section et reprendre là où on s'est arrêté, en le disant
  en une ligne.

## Les étapes

Les étapes 3, 5 et 6 s'appuient sur le plugin compagnon tafat (`designkit:interface`, style `designkit:visuel`). Sans lui : parcours en tableau, directions et maquettes décrites en texte, à faire choisir par questions.

| # | Étape | Avec | Sort | Arrêt de l'utilisateur |
|---|-------|------|------|---------------|
| 1 | Cadrer | skill `agentkit:scope` (crible si l'idée est floue) | le besoin cerné, les approches | il choisit l'approche |
| 2 | Produit | skill `agentkit:product` (`couches/strategie.md`, `besoins.md`, `modele-conceptuel.md`) | document de design (pour Claude) | il valide le résumé par questions |
| 3 | Parcours | `produit/couches/parcours.md` (breadboard, pour Claude), schéma selon le style `designkit:visuel` (Penpot quand il sera installé) | l'enchaînement des écrans, en formes | il valide |
| 4 | Existant | `designkit:interface`, phase 1 (état de l'art du domaine) | références réelles et clichés du secteur | il lit |
| 5 | Direction | skill `designkit:interface`, phases 1 et 2 | 3 directions issues du sujet, DESIGN.md | il choisit |
| 6 | Maquettes | skill `designkit:interface`, phases 3 à 5, onglet Orca | écrans clés | il valide |
| 7 | Construire | agent `agentkit:planner`, puis worktree et workflow `agentkit:deliver` | code testé, PR | aucun (autonomie) |
| 8 | Vérifier | `designkit:interface`, phase 5 et `regles/casser.md`, skill `agentkit:test`, relecture de `agents.md` | preuve que ça marche | compte-rendu |

Détail par étape :

1. **Cadrer** : `agentkit:scope` au niveau 3. Un cahier des charges en vrac se lit d'abord en entier, puis
   se trie en questions (ce qui est clair ne redevient pas une question). Sortie : l'approche choisie.
2. **Produit** : le document de design de `agentkit:scope` (étape 5), enrichi par les couches de `agentkit:product`.
   Il va dans `docs/specs/` du dépôt, ou dans le vault (`idees/`) tant qu'il n'y a pas de dépôt. Son
   contrôle par un sous-agent neuf reste obligatoire. Arrêt : résumé, puis une question par décision.
3. **Parcours** : le breadboard complet (écrans, gestes, états vide, erreur, premier lancement) va dans
   le document de design. L'utilisateur voit une histoire : un cas réel suivi de gauche à droite, étapes
   numérotées, un couloir par acteur, l'échec en flèche de retour rouge avec sa cause ; l'écran et le
   détail de chaque étape au survol ou au clic (style `designkit:visuel`, « Limite de mots » et « Parcours,
   processus »). Jamais la carte des écrans : 59 mots et pourtant incomprise (2026-12-12). Page marquée
   `<meta name="asif-schema">`, ouverte dans un onglet Orca (le hook `guard-schema-mots` refuse un
   schéma trop chargé), puis questions sur ce qu'il a vu.
4. **Existant** : l'état de l'art du domaine de la phase 1 de `designkit:interface` ; la piste choisie nourrit l'étape 5.
5. **Direction** : `designkit:interface`, phases 1 et 2 (3 directions issues du sujet, jamais une déjà utilisée, direction notée dans le `DESIGN.md`).
   Arrêt : il choisit ; écrire le verdict dans `moi/journal-directions.md`.
6. **Maquettes** : les écrans clés du parcours dans la direction choisie (règle `front-design` de tafat, onglet
   Orca à côté). Arrêt : il valide, ou on reboucle sur l'écran corrigé.
7. **Construire** : plus aucune question jusqu'au résultat vérifié (`autonomie.md`). La porte dure de
   `agentkit:scope` est levée par les arrêts 2 à 6.
8. **Vérifier** : relecture d'interface, pires données, `agentkit:test` sur l'app qui tourne, relecture de code
   selon `agents.md`, fusion. Compte-rendu dans la discussion, avec une ⚠️ pour ce qui n'est pas vérifié.
   Noter « livré » dans la section `## Chaîne` de la fiche.
