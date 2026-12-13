# Orientation : audit des sept couches

*Cadre et principes : `../SKILL.md`.*

Diagnostic rapide pour trouver les décisions vivantes que les autres guides travaillent. Il cartographie l'état
des décisions aux sept couches, identifie le goulot (la couche la plus basse avec des décisions non résolues ou
risquées) et recommande où concentrer l'effort. Ce n'est pas une plongée dans une couche : la sortie est un audit
court et une recommandation, pas un rapport.

Il évalue : si les décisions clés existent à chaque couche et leur solidité ; si ce qu'on croit solide est en fait
une hypothèse ; quelle couche fondatrice a du travail non résolu qui fait peser un risque sur tout ce qui est
au-dessus.

Signes d'un bon audit : le goulot est nommé précisément, les couches « Supposé » sont distinguées des « Solide »
(elles demandent des réponses différentes), la recommandation pointe un guide précis avec une raison.

## Session guidée

Demander à l'utilisateur (ou lire le contexte) :
1. Quel produit ou quelle fonctionnalité ?
2. Quel défi de design maintenant ?
3. Où en est le travail : exploration, design actif, correction d'un produit existant ?

Repérer quelles couches ont déjà été travaillées et lesquelles sont minces ou absentes. Garder la trace légère :
le tableau d'audit suffit le plus souvent.

## Audit par couche

Une ou deux questions ciblées par couche. Noter : **Solide** / **Partiel** / **Supposé** / **Faible** /
**Pas commencé** / **Sans objet**.

- Comportement observé : quelle recherche utilisateur existe (entretiens, observation, analytics) ? Ou surtout ce
  que l'équipe croit que les utilisateurs font ?
- Domaine : à quel point comprend-on l'espace où le produit opère (concepts réels, terminologie, façon de penser
  des gens avant le produit) ?
- Besoins : peut-on dire ce que les utilisateurs cherchent à accomplir (le travail à faire et pourquoi), pas en
  fonctionnalités ? Existe-t-il des job stories ou équivalent ?
- Stratégie produit et service : sait-on quel besoin précis ce travail vise et quel résultat métier il doit
  faire bouger ? Le lien opportunité / objectif est-il explicite ou informel ?
- Modèle conceptuel : le produit a-t-il un modèle clair des objets qu'il manipule (ce qui existe, comment ça se
  relie, quel vocabulaire) ? Partagé dans l'équipe, ou une version par personne ?
- Structure d'interaction et parcours : a-t-on une image claire des parcours clés (lieux, étapes, points de
  décision) : breadboard, flux, code qui tourne, ou description qu'on sait raconter ?
- Surface : existe-t-il un design system, un langage visuel ou une bibliothèque de composants où ceci doit
  s'insérer ?

## Tableau

```
Couche                          | État        | Notes
--------------------------------|-------------|----------------------------------------
Comportement observé            |             |
Domaine                         |             |
Besoins                         |             |
Stratégie produit et service    |             |
Modèle conceptuel               |             |
Structure d'interaction         |             |
Surface                         |             |
```

## Analyse du goulot

Le goulot est la couche la plus basse en état Faible, Supposé ou Pas commencé. Dire clairement quelles décisions
manquent et quel risque cela crée pour les couches au-dessus.

Signaler aussi les couches supposées : traitées comme décidées mais jamais vérifiées. Les hypothèses qui
paraissent solides cachent souvent les décisions les plus dangereuses.

Si une échéance ou une contrainte change le calcul, le dire : le bon geste n'est parfois pas le plus
fondamental, et il faut nommer ce compromis plutôt que l'ignorer.

## Recommandation

Recommander un guide à lire ensuite, avec la raison :

- Modèle conceptuel : `modele-conceptuel.md`
- Stratégie : `strategie.md`
- Besoins : `besoins.md`
- Domaine : `domaine.md`
- Parcours : `parcours.md`
- Comportement observé : `comportement-observe.md`
- Surface : `surface.md`

Finir par : « On travaille [couche] maintenant, ou y a-t-il quelque chose dans ce tableau à contester d'abord ? »
