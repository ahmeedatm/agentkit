# Domaine : cartographier ce qui existe avant le produit

*Cadre et principes : `../SKILL.md`. Bibliothèque de techniques, pas un script.*

La couche domaine cartographie ce qui existe dans le monde réel indépendamment de tout produit : concepts,
terminologie, processus, relations et modèles mentaux que les utilisateurs apportent. C'est de l'observation, pas
du design.

## Les décisions de cette couche

- Les concepts clés du domaine et leurs relations
- Le langage employé, et où il entre en conflit ou diverge
- Les coutures naturelles : communautés qui utilisent les mêmes mots différemment
- Les événements et processus qui structurent l'activité dans le temps

Domaine déjà bien compris et incontesté : cette couche est peut-être inutile, aller droit à
`modele-conceptuel.md`.

## Garde-fous

- Ne pas résoudre les contradictions, les consigner. Un langage de domaine brouillon est une donnée : il signale
  où des communautés ont divergé et où le produit devra choisir. La résolution appartient au modèle conceptuel.
  Noter les synonymes (même chose, noms différents) et la polysémie (même nom, choses différentes selon le
  contexte) comme des constats, pas des problèmes.
- Rester dans le monde réel : recadrer dès que les réponses dérivent vers des décisions de produit ou
  d'interface. La question est toujours comment le domaine fonctionne avant que le produit y entre.
- Vrais objets contre instances (pour la moisson de noms). Un vrai objet est instanciable (on peut en avoir
  plusieurs), structuré (ses propres attributs) et utile (les gens s'y intéressent en soi). Attention aux
  instances prises pour des objets : « CAC », « ROAS », « LTV » ne sont pas des objets mais des instances d'un
  objet, **Metric**. Marquer chaque nom : objet / attribut / instance ou valeur / flou. Ne pas filtrer
  agressivement : le modèle conceptuel trie.
- Croyances contre réalité. Si on cartographie ce que l'équipe croit plutôt que des faits étudiés, le dire tout
  au long : c'est le modèle de l'équipe, pas forcément l'expérience des utilisateurs.

## Techniques

Choisir selon le cas ; carte de concepts plus audit de terminologie forment le noyau habituel.

| Technique | À utiliser quand |
|---|---|
| Cartes de concepts / bulles (`graph TD`/`LR`) | Domaine complexe et mal compris. Nœuds et liens informels montrent comment les concepts se relient sans structure prématurée. |
| Audit de terminologie | Pour chaque concept : noms utilisés, qui utilise lequel et quand, synonymie ou polysémie. Ne pas désigner de gagnant. |
| Cartographie des contextes bornés | Les communautés partagent un vocabulaire en interne mais divergent entre groupes. Nommer et décrire chaque couture : elle comptera à la définition du modèle. |
| Moisson de noms | Compiler tous les noms rencontrés, marqués objet / attribut / instance ou valeur / flou. Matière première du modèle conceptuel. |
| Event storming du domaine (Brandolini) | Domaine riche en processus. Nommer les événements marquants au passé sur une frise, avec déclencheurs et résultats. Les objets entourés d'événements auront sans doute besoin de diagrammes d'états. |
| Entretiens d'experts | Le savoir du domaine vit dans les gens, pas les documents : fait émerger le savoir tacite et les termes contestés. |
| Analyse de documents et d'artefacts | Le domaine produit contrats, formulaires, factures qui révèlent structure et vocabulaire naturels. |
| Analyse concurrentielle | Entrée dans un domaine établi : les produits existants montrent comment d'autres l'ont modélisé, et où ils divergent. |
| Observation en immersion | Flux de travail difficiles à formuler : regarder révèle ce que les gens font. |

## Avec l'utilisateur

Ouvrir en demandant quel domaine on cartographie, qui y opère et ce que les gens cherchent à accomplir avant
tout produit. Puis faire émerger les concepts : écouter les noms (objets candidats), les verbes (processus) et
le vocabulaire naturel, y compris ce que les gens appellent réellement les choses.

Proposer la technique qui colle à la question vivante : carte de concepts si les relations sont floues, audit de
terminologie si le langage est contesté, event storming si le domaine est riche en processus. Le prochain geste
utile, pas tous.

Garder seulement le résidu : la carte de concepts si elle a mérité sa place, conflits de terminologie et
contextes bornés documentés, événements clés, moisson de noms. C'est de la matière première, pas un document fini.

Domaine cartographié : la moisson de noms est le point de départ de `modele-conceptuel.md`.
