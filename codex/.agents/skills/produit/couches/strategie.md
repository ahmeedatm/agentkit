# Stratégie produit et service : résultats, opportunités, paris

*Cadre et principes : `../SKILL.md`. Bibliothèque de techniques, pas un script.*

La stratégie est la première couche de l'espace de la solution : la compréhension du problème se convertit en
décisions délibérées de périmètre et de direction. Elle tient aux choix : quels besoins servir, quels résultats
métier viser.

## Les décisions de cette couche

- Le résultat métier que ce travail sert
- Quelles opportunités utilisateur (besoins, douleurs, désirs) se relient vraiment à ce résultat
- Quels paris de solution on place sur ces opportunités
- Comment tester à bas coût les hypothèses les plus risquées
- Quels paris poursuivre d'abord, et pourquoi

Résultat et paris déjà clairs : ne pas reconstruire l'arbre pour lui-même.

## Garde-fous

- Le résultat est mesurable, significatif et borné. Pas « faire grandir le produit » mais « augmenter la part
  d'utilisateurs qui s'activent dans les 30 premiers jours ». Un résultat par arbre.
- Les opportunités sont des besoins, douleurs ou désirs de clients, ancrés dans un moment du parcours : énoncés
  à la première personne, dans l'espace du problème (« je ne sais pas quel service de streaming a ce film »),
  ni job stories ni fonctionnalités. Test du retournement : si on peut la reformuler en fonctionnalité, c'est
  une solution déguisée. Rester précis, pas générique. Grouper les opportunités par moment du parcours : cela
  expose les opportunités vagues et les moments laissés sans réponse (Teresa Torres).
- Chaque opportunité se relie au résultat. Si la servir ne ferait pas bouger le résultat, elle n'a pas sa place
  dans cet arbre.
- Chaque pari nomme son hypothèse la plus risquée, et il y a plusieurs paris par opportunité : résister à la
  convergence précoce.
- Chaque expérience est le moyen le moins cher de tester l'hypothèse centrale : des jours, pas des mois.

## Techniques

L'arbre opportunités-solutions est le défaut ; les autres servent des questions stratégiques particulières.

| Technique | À utiliser quand |
|---|---|
| Arbre opportunités-solutions (Teresa Torres) | Défaut. Rend explicite résultat, opportunité, solution, expérience. Bon pour une découverte continue. |
| Paris de solution | Pour une opportunité choisie : *« Nous pourrions [solution], ce qui, selon nous, [servirait l'opportunité] parce que [raisonnement]. »* En produire plusieurs ; nommer l'hypothèse clé de chacun. |
| Expériences | Test le moins cher de l'hypothèse centrale d'un pari : prototype, fausse porte, concierge, entretien ciblé, analyse de données. |
| Impact mapping (Gojko Adzic) | B2B avec plusieurs parties prenantes qui doivent chacune changer de comportement. |
| Cartographie d'un portefeuille de jobs | Beaucoup de job stories : décider lesquelles viser par fréquence, gravité, adéquation stratégique. |
| Feuille de route Maintenant / Ensuite / Plus tard | L'équipe a besoin d'une vue partagée du calendrier des paris. |
| Analyse de Kano | Trier les fonctionnalités candidates en hygiène, performance, plaisir. |
| HEART / North Star (Google / Amplitude) | Choisir la métrique de résultat. HEART structure le choix ; North Star le réduit à une seule. |
| Cartographie de Wardley | Le positionnement dépend de la place des capacités sur la courbe d'évolution ; construire, acheter, s'associer. |
| Groupement / dégroupement (Christensen) | Le produit doit-il posséder plus du flux de travail, ou un seul job avec précision ? |
| NPE Canvas | Produits grand public : Narrative, Primitive, Enablers. |
| Parcours utilisateurs critiques (Google / Reforge) | Quels flux prioriser : le chemin minimal vers la valeur centrale (fort trafic, fort revenu, critique pour une métrique). |

Arbre en diagramme (`graph TD`) : résultat en haut, puis opportunités groupées par moment du parcours, puis
paris, puis expériences. De haut en bas se lit comme une dépendance, pas une séquence.

## Avec l'utilisateur

Fixer d'abord le résultat voulu, en poussant vers la précision. Puis cartographier les opportunités qui s'y
relient (garde-fous ci-dessus), produire des paris pour celles qui valent la peine, identifier l'expérience la
moins chère pour la plus prometteuse. Prioriser par taille de l'opportunité, risque de l'hypothèse, effort et
réversibilité : commencer par forte taille, risque gérable et chemin d'expérience clair, pas forcément le plus
ambitieux.

Proposer la technique qui colle à la question : un arbre pour tout relier, Kano ou portefeuille de jobs pour
choisir parmi beaucoup de candidats, Wardley ou groupement pour le positionnement. Ne pas toutes les lancer.

Garder seulement le résidu : le résultat, l'arbre des opportunités (groupées par moment du parcours), les 2 ou
3 meilleurs paris avec leurs expériences, les paris différés à reprendre, les questions ouvertes (hypothèses non
testées, besoins non fondés). Si les besoins en dessous étaient faibles ou supposés, le dire clairement : la
stratégie est alors un pari sur des hypothèses.

Les paris retenus définissent ce qu'il faut concevoir ensuite : les objets, relations et vocabulaire avec
lesquels ces solutions travaillent, dans `modele-conceptuel.md`.
