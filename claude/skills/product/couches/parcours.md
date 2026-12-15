# Parcours : structure d'interaction et flux

*Cadre et principes : `../SKILL.md`. Bibliothèque de techniques, pas un script.*

La couche structure d'interaction et parcours définit comment une personne interagit avec le produit : les
lieux où elle navigue, les affordances disponibles, le contenu présenté et le flux entre états. Elle se place
au-dessus du modèle conceptuel (ce qui existe) et sous la surface (à quoi cela ressemble).

Un breadboard est toujours pour un utilisateur précis, dans une situation précise, qui fait un travail précis.
Connaître la job story avant de commencer.

## Les décisions de cette couche

- Les lieux distincts que ce flux traverse
- Ce que l'utilisateur peut faire dans chaque lieu, et où mène chaque action
- Le contenu dont chaque lieu a besoin
- Ce qui se passe sur les chemins d'échec, états vides et cas limites
- Si le flux est aussi simple que possible tout en servant le job

Si le modèle conceptuel en dessous n'est pas stable, les flux bâtis dessus sont souvent à refaire : le vérifier
d'abord (`modele-conceptuel.md`).

## Garde-fous

- Chaque affordance a une destination nommée. « Valider → où ? » Si on ne sait pas la nommer, c'est une
  décision non prise.
- Les bords sont des étapes obligatoires, pas des après-coups. Faire le breadboard des chemins d'échec
  (validation, erreur serveur, déconnexion, délai dépassé, édition concurrente), des états vides et de
  chargement, de l'état après l'action et du chemin d'annulation. Chaque trou est une décision de design non
  prise : la nommer.
- Pas d'objets brisés. Pour chaque objet du modèle dans ce flux, ses attributs et ses actions doivent être
  disponibles ensemble, pas éparpillés sur des écrans sans liens.
- Pas d'objets isolés. Chaque relation du modèle doit être visible et navigable dans le flux, ou il doit y avoir
  une décision délibérée qu'elle n'a pas à l'être.
- Le vocabulaire suit le langage omniprésent du modèle.
- Nommer les lieux est une décision de design : descriptifs et parlants pour l'utilisateur (« Tableau de
  bord de parrainage », pas « Page 3 »).
- Rester minimal. Plus de 5 ou 6 lieux pour une seule job story signale qu'on peut en fusionner.

## Notation du breadboard

```
Nom du lieu
- affordance → lieu de destination
- affordance → lieu de destination
[ contenu montré dans ce lieu ]
```

## Techniques

Le breadboard est le défaut ; les autres servent des situations particulières.

| Technique | À utiliser quand |
|---|---|
| Breadboard (Ryan Singer / Shape Up) | Défaut. Notation texte qui force à régler la logique d'interaction avant que le design visuel rende les changements coûteux. |
| Parcourir le flux en tant qu'utilisateur | Raconter : « Je suis un utilisateur qui [situation]. J'arrive à [lieu], je vois [contenu], je veux [motivation], donc je [affordance]… » Parcourir le chemin heureux, puis chaque bord. Le moyen le plus rapide de trouver les décisions non prises. |
| Cartographie d'histoires (Jeff Patton) | Produit complexe, nombreux types d'utilisateurs, planification incrémentale. Activités, tâches, histoires sur une frise. |
| Analyse de tâche | Refonte d'un flux existant : décomposer la tâche actuelle pour trouver où se concentrent frottements, erreurs et contournements. |
| Service blueprint | Le flux traverse plusieurs canaux ou implique des opérations en coulisses (personnel, systèmes, tiers). |
| Parcours utilisateurs critiques | Choisir quel flux travailler : le chemin minimal vers la valeur centrale (fort trafic, fort revenu, critique pour une métrique). |
| Diagramme de flux (`graph LR`) | Ce que l'utilisateur regarde : le flux se lit de gauche à droite. Le breadboard texte reste l'artefact de Claude ; le détail conditionnel passe au survol, pas dans les boîtes. |

## Avec l'utilisateur

Établir quelle job story le flux sert, où l'utilisateur démarre et à quoi ressemble le succès. En refonte,
décrire d'abord le flux actuel : il révèle des décisions déjà prises, beaucoup sans le vouloir. Puis nommer les
lieux, relier affordances et destinations, parcourir le flux y compris ses bords avec les garde-fous
ci-dessus. Les conditions (quand une affordance est ou n'est pas disponible) cachent souvent les vraies décisions.

Proposer la technique qui colle : breadboard pour la plupart des flux, analyse de tâche pour une refonte,
cartographie d'histoires quand il y a beaucoup à planifier. Le prochain geste utile, pas toutes.

Garder seulement le résidu : le breadboard (lieux, affordances, destinations, contenu, états conditionnels clés),
un diagramme de flux s'il aide l'orientation, les décisions ouvertes (trous et cas limites non résolus) et les
risques qui dépendent de décisions non réglées dans les couches basses.

Le breadboard sert à Claude et aux sous-agents (document de design) ; l'utilisateur ne le lit pas. Ce qu'on lui
montre est une histoire : un cas réel de gauche à droite, un couloir par acteur, chaque lieu au survol
de l'étape où il sert, jamais la carte des lieux ni le breadboard recopié dans des boîtes (style
`designkit:visuel`, « Limite de mots » et « Parcours, processus » ; étape 3 de `agentkit:project`).

Un breadboard définit la logique d'interaction sans s'engager sur la forme visuelle. Avant de passer à la
surface (`surface.md`), s'assurer que le modèle conceptuel en dessous est stable.
