# Comportement observé : ce que les gens font vraiment

*Cadre et principes : `../SKILL.md`. Bibliothèque de techniques, pas un script.*

La couche la plus proche de la réalité : ce que les utilisateurs font réellement, pas ce que nous croyons ou
souhaitons. Tout ce qui est au-dessus est de l'interprétation ; celle-ci est la source.

Deux situations, détecter laquelle s'applique et le dire :
- Planifier : pas encore de recherche, concevoir une étude.
- Synthétiser : du matériel existe, lui donner du sens.

Recherche partielle : synthétiser l'existant d'abord, puis planifier pour combler les trous.

## Les décisions de cette couche

- Les questions précises auxquelles il faut répondre sur les utilisateurs
- Les preuves qui existent déjà et leur fiabilité
- Comment recueillir ce qui manque
- Les motifs solides contre ce qui reste une hypothèse

## Garde-fous

- Rester près des données brutes : observations précises, proches de la source (ce que les gens ont dit, fait,
  ressenti), pas résumées en conclusions.
- Ancrer dans quelque chose de vu ou d'entendu, pas dans les croyances de l'équipe.
- Marquer la confiance : observé / inféré / supposé. Une affirmation « observée » doit avoir son verbatim
  citable dans la même note ; sans preuve citable, elle est inférée.
- Nommer les trous de recherche au lieu de les masquer.
- Les contournements sont un signal : un besoin assez réel pour motiver de l'improvisation est un besoin fort.

## Techniques

### Planifier une étude

| Technique | À utiliser quand |
|---|---|
| Définir l'objectif d'apprentissage | Toujours en premier. Dépasser « mieux comprendre les utilisateurs » pour 2 ou 3 questions précises : « qu'est-ce qui pousse quelqu'un à parrainer un ami, et qu'est-ce qui le fait hésiter ». |
| Entretiens JTBD | Comprendre déclencheurs, motivations, craintes. Interroger sur une expérience passée réelle, pas des hypothèses. Trame : ouverture (« raconte la dernière fois où tu… »), chronologie (déclencheur, ce qui a été essayé), motivations (espoirs, inquiétudes), clôture. |
| Enquête contextuelle / observation | Ce que les gens disent diffère de ce qu'ils font : regarder le vrai travail pour le comportement tacite. |
| Journal de bord | Comportement étalé dans le temps ou rare : les utilisateurs notent au fil des événements. |
| Analyse de tickets d'assistance / d'avis | Produit existant avec du signal accumulé : les points de douleur à grande échelle sans recruter. |
| Revue d'analytics | Ce que les utilisateurs font (pas pourquoi). Complète le qualitatif, ne le remplace pas. |
| Observation d'usage | Où les gens buttent ou réussissent sur un produit existant. |

Pour les entretiens, prévoir la synthèse d'avance : une observation par note, étiquetée de la question à laquelle
elle répond, citations brutes plutôt que résumés. 6 à 10 entretiens qualitatifs suffisent en général à la
saturation.

### Synthétiser du matériel

| Technique | Pour |
|---|---|
| Extraire les observations | Sortir les choses concrètes dites, faites ou ressenties, sans interprétation. De mémoire, demander : le plus surprenant ? ce qui est revenu ? où ont-ils buté sans qu'on s'y attende ? |
| Regrouper en motifs | Grouper par situations récurrentes, motivations communes, craintes partagées, contournements. |
| Job stories candidates | *Quand [situation], je veux [motivation], pour pouvoir [résultat].* Vérifier que le « Quand » est précis et que le « veux » est une motivation, pas une solution ; marquer la confiance. |
| Repérer les trous | Ce que les observations ne disent pas encore : ils deviennent une session « Planifier ». |

## Avec l'utilisateur

D'abord savoir ce qui existe (entretiens, enregistrements, tickets, analytics) et dire le mode. Écouter les noms
(objets candidats du domaine) et le langage naturel des utilisateurs : cela alimente `domaine.md`.

Proposer la technique qui colle : en Planifier, la méthode adaptée à l'objectif d'apprentissage ; en Synthétiser,
extraction, motifs, puis histoires candidates. Faire le prochain geste utile, pas toute la batterie.

Garder seulement le résidu : observations brutes clés, motifs avec leurs preuves, job stories candidates avec
niveau de confiance, trous de recherche nommés.

Les job stories candidates sont prêtes à être affinées dans `besoins.md`.
