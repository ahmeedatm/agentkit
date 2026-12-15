---
name: product
description: >-
  Charger pour analyser, auditer ou structurer un produit par couches (besoins,
  stratégie, domaine, modèle conceptuel, parcours, surface, comportement
  observé), ou pour un travail de product owner - user stories (format Cohn,
  critères Gherkin), carte d'histoires, découper un epic trop gros, préparer le
  backlog, choisir un cadre de priorisation (RICE, ICE), feuille de route,
  vérifier qu'une version est prête à sortir. Pas pour mener une conversation
  d'idée avec l'utilisateur : c'est scope.
---
# Product : la porte « Layers of Product Design » et les guides de product owner

Une seule skill visible ; les guides de `couches/` et de `guides/` se lisent à la demande. Chemins relatifs à
`~/.local/share/agentkit/skills/product/`. Les sept guides de product owner étaient des skills séparées jusqu'au
2026-12-15.

## Product ou scope

- `agentkit:scope` mène la conversation avec l'utilisateur : idée floue, crible, salves `AskUserQuestion`, document de
  design, porte dure. Elle décide quoi construire et pourquoi.
- `agentkit:product` est une boîte à méthodes : où est la couche faible d'un produit, quel objet, quel parcours, quel
  vocabulaire, quelles stories. Elle ne pose pas les questions à sa place et ne remplace pas son document.
- Idée à lancer ou design à écrire : `agentkit:scope`. Analyser ou restructurer un produit qui existe (le sien, un
  concurrent, un projet du vault), ou travail de backlog : `agentkit:product`.
- `agentkit:scope` peut ouvrir un guide de `agentkit:product` quand une salve touche une couche précise : besoins mal
  fondés (`couches/besoins.md`), objets et vocabulaire flous (`couches/modele-conceptuel.md`), parcours
  (`couches/parcours.md`), choix entre paris (`couches/strategie.md`). Elle garde la main sur les questions et
  le document ; le guide fournit la technique et les garde-fous.
- Plusieurs couches ou diagnostic complet : lire cette porte, puis les guides.

## Guides de product owner

| Besoin | Guide |
|---|---|
| Écrire une user story (format Cohn, critères Gherkin) | `guides/user-story/guide.md` |
| Carte d'histoires : activités, étapes, tranches de livraison, MVP | `guides/story-mapping/guide.md` |
| Epic ou story trop gros à estimer ou livrer : le découper | `guides/splitting/guide.md` |
| Préparer le backlog : compris, petit, testable | `guides/backlog-refinement/guide.md` |
| Choisir un cadre de priorisation (RICE, ICE, valeur/effort) | `guides/prioritization/guide.md` |
| Feuille de route de la stratégie au séquencement | `guides/roadmap/guide.md` |
| Version prête à sortir : tests, déploiement, suivi, retour arrière | `guides/release-readiness/guide.md` |

Chaque guide garde sa licence (CC BY-NC-SA 4.0), son modèle et ses exemples dans son dossier.

## Le cadre

Sept couches en trois zones. Elles se supportent : une couche basse faible fait remonter de la dette d'UX.

- Réalité : complexe, contradictoire, source de tout apprentissage.
- Espace du problème (connaissance tirée de la réalité) : 1. comportement observé, 2. domaine, 3. besoins.
- Espace de la solution (décisions délibérées) : 4. stratégie produit et service, 5. modèle conceptuel,
  6. structure d'interaction et parcours, 7. surface (mots, visuels, retours, hiérarchie).

Pas un processus linéaire : on entre n'importe où, mais on vérifie toujours si les fondations en dessous tiennent.
Inspiré de Jesse James Garrett, *The Elements of User Experience* (2000).

## L'aiguillage

| Besoin | Guide |
|---|---|
| Ne pas savoir où concentrer l'effort : audit des sept couches, goulot | `couches/orientation.md` |
| Plan d'étude ou synthèse de recherche : ce que les gens font vraiment | `couches/comportement-observe.md` |
| Concepts, termes en conflit, contextes bornés du domaine | `couches/domaine.md` |
| Besoins, douleurs, désirs, job stories, priorités | `couches/besoins.md` |
| Résultat visé, paris, expériences pas chères | `couches/strategie.md` |
| Objets, relations, états, vocabulaire (couche la plus porteuse) | `couches/modele-conceptuel.md` |
| Lieux, actions, cas limites, chemins d'échec (breadboard) | `couches/parcours.md` |
| Audit ou décisions de surface : vocabulaire, retours, hiérarchie, accessibilité | `couches/surface.md` |

Chaque guide est une bibliothèque de techniques pour une couche, pas un script à dérouler.

## Comment s'en servir

1. Trouver les décisions vivantes : qu'est-ce qui est vraiment indécis, risqué ou à faire remonter ? Rien de vivant
   à cette couche : le dire et passer, sans fabriquer du travail.
2. Proposer une ou deux techniques qui collent à la décision, laisser l'utilisateur choisir.
3. Travailler la décision, ne garder que le résidu : quelques lignes, parfois un schéma, pas un rapport.

## Principes (valables pour toutes les couches)

1. Des décisions, pas des livrables : nommer la décision, pas seulement le diagramme.
2. Découvrir avant de résoudre : faire apparaître une décision qu'on ignorait avoir à prendre vaut souvent plus.
3. Une couche à la fois : mélanger problème et solution, ou surface et modèle, brouille tout.
4. Vérifier les fondations avant de monter ; signaler l'instabilité.
5. Le modèle conceptuel est la couche porteuse la plus négligée : lui donner plus d'attention qu'il n'en paraît
   mériter.
6. Signaler les mauvaises décisions déjà prises, pas seulement les manquantes.
7. Mener, ne pas se laisser mener : pas de surface avant les décisions de fond.
8. Principe de design contre détail d'implémentation : dire ce qui doit arriver du point de vue de
   l'utilisateur ; si c'est lié à l'implémentation, poser la question proprement pour une discussion avec
   l'ingénierie, sans forcer de réponse.
9. Capturer des décisions, pas des transcriptions : décisions prises, décisions révélées, questions ouvertes.
10. Pousser en avant, tirer en arrière : si le travail d'une couche semble flotter, regarder une ou deux couches
    au-dessus (un parcours, un écran, un pari) pour voir ce dont elle a besoin, puis redescendre. Sonder vers le
    haut pour apprendre n'est pas figer vers le haut pour construire.

## Le temps : à sonder de soi-même

Souvent oublié, concentré en deux couches.

- Modèle conceptuel : états intermédiaires d'une action (enregistrement, traitement, approbation), retard de
  lecture (écrit mais pas encore visible), temporalité d'une relation (« tous les produits d'Europe » : le groupe
  maintenant ou son évolution ?), sémantique de suppression (archive, corbeille, suppression dure ou
  réglementaire), historique.
- Parcours : état après l'action (que voit-on après l'envoi ?), mises à jour optimistes ou pessimistes, états
  vide, de chargement, partiel, chemins d'erreur (validation, serveur, réseau coupé, édition concurrente).

## Signaux d'échec d'objet (Sophia Prater)

- Métamorphe : un même objet sous des formes très différentes selon le contexte (cohérence de surface, ou
  modèle qui ne définit pas l'objet).
- Masqué : des objets de types différents qui se ressemblent (traitements visuels distincts, ou modèle qui ne les
  différencie pas).
- Brisé : données et actions d'un objet éparpillées sans lien : problème de parcours, `couches/parcours.md`.
- Isolé : objets sans relations visibles : problème de modèle, `couches/modele-conceptuel.md`.

Heuristiques de Nielsen : « correspondance entre le système et le monde réel » se joue presque toujours dans le
modèle conceptuel, pas en surface ; « contrôle et liberté de l'utilisateur » est une décision de parcours.
Corriger en surface soigne le symptôme.

## Garder une trace

Optionnel et léger. Demander une fois, tôt : garder le résumé dans la conversation, ou l'écrire (dépôt :
`docs/specs/`, sans dépôt : le vault). Toujours bref. Diagrammes Mermaid : `<br/>` pour les retours à la ligne
dans les libellés, pas `\n`.
