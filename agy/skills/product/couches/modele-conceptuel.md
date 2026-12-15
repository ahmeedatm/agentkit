# Modèle conceptuel : objets, relations, états, vocabulaire

*Cadre et principes : `../SKILL.md`. Bibliothèque de techniques, pas un script.*

Le modèle conceptuel est la couche porteuse la plus négligée. Il définit les objets que le produit reconnaît,
comment ils se relient, dans quels états ils peuvent être et le vocabulaire de tout cela : une décision délibérée
sur la façon dont le produit modélise son domaine, indépendante de toute interface.

Ce n'est pas le modèle mental brouillon des utilisateurs (c'est la couche domaine), ni un schéma de base de
données, une maquette ou un flux. Mais l'écart entre ce modèle et ce que les ingénieurs construisent compte : un
grand écart non examiné est à la fois une dette d'UX (l'utilisateur rencontre un produit qui contredit le modèle)
et une dette technique (le système évolue mal).

## Les décisions de cette couche

- Quels objets le produit reconnaît, et où se situe la frontière de chacun
- Comment ils se relient : cardinalité, et rôles nommés quand un objet en joue plusieurs
- Ce qu'un utilisateur peut faire à ou avec chaque objet
- Dans quels états un objet peut être, et quelles transitions comptent
- Le vocabulaire du produit : un nom par concept, un concept par nom

Si aucune n'est vraiment ouverte, cette couche est peut-être inutile pour l'instant : le dire plutôt que la
travailler pour la forme.

## Garde-fous

À appliquer à ce qu'on produit, dans n'importe quel ordre. C'est la partie de forte valeur de cette couche.

- Vrais objets seulement. Un vrai objet est instanciable (on peut en avoir plusieurs), structuré (ses propres
  attributs) et utile (l'utilisateur s'y intéresse en soi). Cela attrape deux erreurs : un attribut promu en
  objet et, plus souvent, des instances prises pour des objets : « CAC » et « ROAS » ne sont pas des objets
  mais des instances d'un seul objet, **Metric**. Quand plusieurs noms sont de même nature, modéliser le type
  comme objet ; les noms précis sont des instances ou valeurs.
- Attributs qui sont en réalité des relations. Si un attribut est juste le nom ou l'identifiant d'un autre objet
  du modèle, le modéliser en relation sans le dupliquer.
- Nommer le rôle quand un objet en joue plusieurs : « appartient à un User (comme parrain) », pas « appartient à
  un User ».
- Aucun ajout spéculatif. Chaque objet, attribut, action et relation se rattache à un besoin énoncé. Le
  glissement de périmètre ici se propage à toutes les couches au-dessus. (Se rattacher au vocabulaire de
  stratégie ne compte pas : les mots de stratégie ne sont pas encore des objets.)
- Pouvoir être un objet n'est pas devoir être de première classe. Le test des vrais objets dit qu'une chose
  peut être un objet, pas que le produit doit s'y engager comme entité persistante, avec état. Cette élévation
  est un pari de design qui a un coût. La justifier par un usage concret : quel flux ou quel job force cette
  chose à persister, tenir un état, être retrouvée ? Si rien ne le force, elle est transitoire, ou prématurée.
  Et quand un objet n'existe que par un pari de stratégie non validé, le marquer **provisoire** : le modéliser
  en hypothèse, ne pas le « verrouiller », ne pas bâtir la couche au-dessus avant que le pari soit testé.
- Précision des verbes. Un verbe générique (Modifier, Supprimer, Mettre à jour) cache-t-il des opérations aux
  conséquences réelles différentes ? « Modifier l'adresse » mélange corriger une faute (l'écrasement convient) et
  enregistrer un déménagement (qui doit garder l'historique). Quand un verbe générique peut recouvrir des choses
  vraiment différentes, nommer les opérations séparément : « Corriger l'adresse » contre « Enregistrer un
  changement d'adresse » n'est pas verbeux, c'est précis.
- L'implémentation n'est pas du design. Quand la discussion dérive vers la façon dont une chose est stockée,
  générée ou calculée, recadrer vers ce que l'utilisateur peut faire et ce qui arrive aux choses qui la
  référençaient. Signaler les questions réellement enchevêtrées pour une discussion avec l'ingénierie plutôt que
  de forcer une réponse prématurée.

## Techniques

Prendre celle qui colle à la décision vivante, ne pas toutes les lancer.

| Technique | Pour |
|---|---|
| Moisson de noms + OOUX (Sophia Prater) | Extraire des objets d'une recherche ou de notes de domaine. Défaut quand on a du langage naturel à exploiter. Trier les noms en objets / attributs / instances ou valeurs / écartés (éléments d'UI, abstractions vagues, actions déguisées en noms) avec le test des vrais objets ci-dessus. |
| Définition d'objet | Fixer un objet : ce qu'il est (une phrase, du point de vue de l'utilisateur), ses attributs, ses relations (cardinalité + noms de rôles) et ses actions. |
| Esquisser d'abord le flux (pousser en avant, tirer en arrière) | Le statut d'objet est incertain : savoir si une chose doit être un objet persistant dépend de son usage. Faire le breadboard du flux (`parcours.md`) pour voir ce qui doit persister, tenir un état ou être retrouvé, puis revenir ne formaliser que cela. Souvent le moyen le plus rapide de distinguer un vrai objet d'un objet transitoire. |
| Carte relationnelle des objets (`erDiagram`) | Voir objets et relations ensemble et repérer connexions manquantes, inversées ou parasites. `\|\|`=exactement un, `o{`=zéro ou plusieurs, `\|{`=un ou plusieurs ; patte de corbeau côté « plusieurs » ; les libellés se lisent de la première entité à la seconde. |
| Diagramme de transition d'états (`stateDiagram-v2`) | Pour un objet dont le statut change ce que les utilisateurs peuvent faire : nommer états, transitions et ce que chaque état interdit. |
| Inventaire des actions (CTA) | Lister toutes les actions possibles, tous objets confondus, au même endroit : le vocabulaire d'appels à l'action du produit. Les lister ensemble (pas objet par objet) expose l'incohérence (Ajouter, Créer, Nouveau pour une même opération) et l'aplatissement excessif (un verbe pour des opérations distinctes). |
| Liste du langage omniprésent | Trancher le nommage. Pour chaque concept contesté : terme retenu, alternatives rejetées, pourquoi. Un nom par concept, un concept par nom, dans l'UI, l'aide, les noms d'API et les conversations internes. |
| Sémantique d'interaction / grammaire d'actions (Rosenberg) | Auditer la cohérence et la précision des verbes sur beaucoup d'actions et d'objets. |
| Event storming, commandes et politiques (Brandolini) | Domaine riche en processus : partir de ce qui se passe, remonter aux objets en jeu. |
| Tri de cartes | Vocabulaire flou ou contesté entre utilisateurs ou équipes. |
| Parcourir le produit existant | Refonte : l'UI actuelle révèle le modèle implicite ; le comparer à la façon dont les utilisateurs pensent vraiment. |

Sonder aussi les décisions temporelles de `../SKILL.md` (« Le temps ») : états intermédiaires d'action, retard de
lecture, temporalité des relations, sémantique de suppression, historique, pour tout objet où elles pèsent.

## Avec l'utilisateur

Trouver lesquelles des décisions ci-dessus sont vivantes. Proposer la technique qui colle : moisson de noms s'il
y a de la matière, parcours du produit en refonte, ou définition d'objet directement si les objets sont connus et
que seule leur forme est ouverte. Le prochain geste utile, pas toute la boîte à outils.

Garder seulement le résidu : les définitions d'objets arrêtées (et celles encore **provisoires**, en attente d'un
pari ou d'un flux), tout diagramme qui encode une vraie relation ou un vrai cycle de vie, les choix de
vocabulaire, les questions ouvertes (objets qui semblaient minces, décisions renvoyées à l'ingénierie). Pas de
rapport que l'utilisateur ne relira pas.

Domaine non travaillé : le dire clairement, ce modèle est une hypothèse tant qu'il n'y a pas de preuves.

Objets et actions stables : la suite naturelle est de concevoir comment les utilisateurs s'y déplacent,
dans `parcours.md`.
