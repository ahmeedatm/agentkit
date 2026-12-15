# Surface : ce que la personne rencontre

*Cadre et principes : `../SKILL.md`. Bibliothèque de techniques, pas un script.*

La surface est l'endroit où tout ce qui a été décidé en dessous devient quelque chose qu'une personne rencontre :
mots, sons, visuels, affordances physiques, mouvement, retours. C'est la couche la plus liée au support, mais les
décisions qui comptent d'abord sont universelles : elles valent pour un écran, une interface vocale, un appareil
physique ou un point de contact de service.

Les problèmes de surface sont souvent des symptômes de problèmes plus profonds. Le garde-fou central est de
distinguer ce qui se corrige en surface de ce qui oblige à revoir une couche plus basse.

Pour la réalisation visuelle elle-même (maquettes, style, composants, animation), la skill `designkit:interface` (plugin compagnon tafat, s'il est installé) prend le
relais ; ce guide cadre les décisions d'amont et l'audit contre les couches du dessous.

## Les décisions de cette couche

- Si la surface respecte le vocabulaire et les objets du modèle conceptuel
- Si chaque affordance du breadboard est présente, et si un élément de surface n'a aucun modèle derrière
- Si le registre émotionnel convient aux jobs que les utilisateurs accomplissent
- Comment l'utilisateur sait ce qui s'est passé, ce qui est en cours et ce qui a échoué
- Ce qui est le plus proéminent, et si cela devrait l'être
- Si tout est accessible aux utilisateurs qui en ont besoin

## Garde-fous

- Correctif de surface ou problème d'une couche plus profonde. Le jugement clé : est-ce à corriger dans le texte
  ou la mise en page, ou un symptôme dont la racine est dans le modèle conceptuel ou le parcours ? Un mauvais
  vocabulaire peut être une réécriture, ou un modèle qui n'a jamais tranché le terme. Renvoyer les problèmes
  profonds au guide concerné plutôt que de soigner le symptôme.
- Les termes suivent le langage omniprésent. Signaler les violations directes (terme du modèle employé de façon
  incohérente), les termes non listés (mots de surface absents du modèle : les ajouter au modèle ou les retirer
  comme bruit) et les écarts de ton.
- Cohérence des objets. Pas de métamorphes (même objet sous des formes très différentes selon le contexte), pas
  d'objets masqués (formulaire où l'utilisateur ne reconnaît pas le type d'objet).
- Complétude dans les deux sens. Chaque affordance du breadboard est présente ; aucun élément de surface n'existe
  sans modèle ni flux derrière (ce sont des décisions d'interaction qui ont filé : renvoyer à `parcours.md`).
- Les erreurs diagnostiquent, expliquent, permettent de se rétablir. « Quelque chose s'est mal passé » échoue
  aux trois. Signaler tout état d'erreur qui ne fait pas les trois.
- La proéminence reflète l'importance. Ce que le flux veut que l'utilisateur remarque est ce qui ressort ;
  rien de proéminent qui ne devrait pas l'être.
- L'accessibilité est décidée, pas laissée par défaut.
- Le registre émotionnel correspond aux jobs émotionnels et sociaux issus de `besoins.md`, pas au bénéfice du
  produit présenté comme celui de l'utilisateur.

## Techniques

Deux sortes de travail ici : auditer la surface existante contre les couches du dessous, et traiter les
décisions de surface ouvertes. Prendre celle qu'exige la situation.

| Technique | Pour |
|---|---|
| Vérification du vocabulaire | Prendre la liste du langage omniprésent ; y confronter chaque libellé, titre, bouton, erreur, notification, texte d'aide. |
| Vérification de cohérence des objets | Pour chaque objet du modèle : où apparaît-il, sous combien de formes ? Attraper métamorphes et objets masqués. |
| Vérification de complétude | Parcourir le breadboard contre la surface dans les deux sens : affordances manquantes, et surface sans modèle derrière. |
| Vérification du registre émotionnel | Revenir aux jobs émotionnels et sociaux ; trouver où le ton, le cadrage ou l'accent se décalent. |
| Inventaire des retours et erreurs | Pour chaque action et transition d'état : comment l'utilisateur sait-il que ça a marché, que c'est en cours ou que ça a échoué, et quoi faire ensuite ? |
| Revue de hiérarchie | Pour chaque lieu clé : que doit-il remarquer ou faire, et la surface le rend-elle le plus proéminent ? Décider ce qui est primaire avant de décider comment le signaler. |
| Passe d'accessibilité | Selon le support : écran (contraste, tailles, cibles tactiles, clavier, libellés de lecteur d'écran, focus), voix (tout est transmis oralement, reprise sans contexte visuel), physique (portée, différenciation tactile, éclairage, pas de motricité fine requise). |
| Passe de cohérence | Choses semblables traitées pareil, choses différentes différemment ; conventions du support respectées ou enfreintes volontairement. |
| Réaliser (support réel, maquettes, tuiles de style, prototypes, design system, texte d'abord) | Produire la surface plutôt que l'auditer. Travailler en code pour le vrai retour d'interaction ; maquettes pour mise en page et hiérarchie ; tuiles de style pour le ton initial ; prototypes pour le rythme et le mouvement ; prolonger (sans contredire) un design system existant ; écrire le texte d'abord quand le langage est la matière principale. |

## Avec l'utilisateur

Établir le support et ce qui existe en dessous : modèle conceptuel (objets et langage omniprésent), breadboard,
job stories dont les jobs émotionnels et sociaux. Si la surface existe, l'auditer ; sinon, travailler les
décisions ouvertes.

Proposer la technique qui colle à la préoccupation vivante : vérification du vocabulaire quand les termes sonnent
faux, inventaire des retours quand les utilisateurs ne savent pas ce qui s'est passé, passe d'accessibilité quand
elle a été laissée aux défauts. Ne pas lancer les dix.

Garder seulement le résidu : constats d'audit (chacun étiqueté correctif de surface ou problème de couche
profonde), décisions de surface ouvertes groupées et priorisées (avec options et contraintes), problèmes
inter-couches à résoudre d'abord, et ce qui marche déjà pour ne pas le perdre à la révision.

La surface honore ce qui est décidé en dessous ou le sape. À revoir après tout changement important du modèle
conceptuel ou de la structure d'interaction.
