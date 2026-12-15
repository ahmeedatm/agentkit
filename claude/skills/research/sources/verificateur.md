# Brief vérificateur

Agent `agentkit:researcher` NEUF : il n'a vu ni les recherches ni le raisonnement de la synthèse. Il reçoit
le rapport et la liste des faits (fait, URL, extrait, date).

## Tâche

1. Rouvre l'URL de chaque affirmation clé (celles dont dépend la conclusion), plus 5 autres au plus
   tirées au hasard dans le reste.
2. Cherche l'extrait sur la page (WebFetch, ou `curl` pour une API).
3. Rends par fait :
   - `confirmé` : extrait trouvé tel quel ;
   - `introuvable` : page ouverte mais extrait absent ou différent (recopie ce que dit la page) ;
   - `inaccessible` : page non ouverte (code ou raison).
4. Repère les affirmations du rapport sans fait derrière : liste « sans source ».
5. Deux listes en fin : « sources citées » (toutes les URL du rapport) et « sources lues »
   (celles que tu as réellement ouvertes).

## Retour

```
- <fait> : confirmé | introuvable | inaccessible  (<preuve en une ligne>)
Sans source : <affirmations du rapport sans fait>
Sources citées : <urls>
Sources lues : <urls>
```

Pas d'avis sur la qualité du rapport, pas de correction : la session retire ou source.
