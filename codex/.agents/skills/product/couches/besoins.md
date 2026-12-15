# Besoins : ce que les utilisateurs cherchent à accomplir

*Cadre et principes : `../SKILL.md`. Bibliothèque de techniques, pas un script.*

Les besoins sont ce que nous pensons que les utilisateurs cherchent à accomplir, et pourquoi : une interprétation
construite sur le comportement observé et la connaissance du domaine, pas une capture directe de la réalité.
Cette couche fait le lien entre la matière brute de l'observation et les décisions délibérées de l'espace de la
solution.

Les sorties sont des **opportunités** : besoins (ce qu'ils veulent accomplir), douleurs (ce qui cause du
frottement) et désirs (améliorations qu'ils apprécieraient). Les trois sont valables : les recueillir tous.

## Les décisions de cette couche

- Qui sont exactement les utilisateurs dont on définit les besoins, et dans quelle situation
- Quels travaux ils cherchent à faire : fonctionnels, émotionnels, sociaux
- Quels besoins sont fondés sur des preuves, et lesquels sont des hypothèses
- Quels besoins comptent le plus, et pourquoi

Besoins déjà clairs et fondés : ne pas les recueillir à nouveau, passer à `strategie.md`.

## Garde-fous

- Un besoin, pas une solution. « Quand j'ai besoin d'un rapport, je veux l'exporter en CSV » est une solution :
  pousser vers le besoin sous-jacent.
- Retirer le mécanisme. Si le « Quand » cite votre solution (votre tableau de bord, votre CSM, votre mail
  hebdomadaire), on décrit le système actuel, pas le besoin. Reformuler sans qui ou quoi le sert : qu'est-ce qui
  est vrai de l'utilisateur au moment où il en a besoin ?
- Le « Quand » doit être imaginable : assez précis pour voir le moment (événement, sentiment, rythme, seuil
  franchi). Pousser jusque-là.
- Recueillir aussi les travaux émotionnels et sociaux, chroniquement sous-articulés même quand ils orientent le
  comportement. Les demander explicitement les fait souvent surgir. (Fonctionnel : interaction et modèle ;
  émotionnel : ton et retours de surface ; social : surface, parfois stratégie.)
- Marquer la confiance : observé / inféré / supposé.
- Les contournements sont un signal : un besoin qui motive un tableur ou un mail de contournement est fort.

## Techniques

Les job stories sont le défaut ; les autres servent des situations particulières.

| Technique | À utiliser quand |
|---|---|
| Job stories (JTBD) | Défaut. *Quand [situation], je veux [motivation], pour pouvoir [résultat].* Écarte les solutions ; le « Quand » force la précision. |
| User stories | L'équipe préfère le cadrage par rôle ou un flux Agile existant. |
| Analyse des tâches principales (Gerry McGovern) | Grande base d'utilisateurs : repérer par fréquence les tâches qui comptent. Statistique, par enquête. |
| Persona + scénario | Communiquer à des parties prenantes qui pensent en archétypes. Bon pour l'alignement, moins précis pour le design. |
| Résultats attendus ODI (Ulwick) | Énoncés précis et mesurables : « Minimiser [métrique] quand [contexte]. » Se relie directement à la notation des opportunités. |
| Faire émerger les besoins cachés | Questions pour trouver ce qui est ignoré : ce que les gens font avant et après le moment étudié ; ce qu'ils voudraient ne pas avoir à faire ; ce qu'un contournement sert. |
| Priorisation grossière | Ordonner par importance × mauvaise couverture actuelle : un besoin important et mal servi est une opportunité de forte valeur. Rester grossier : le score précis relève de la stratégie. |

## Avec l'utilisateur

D'abord établir qui sont les utilisateurs et dans quelle situation : pas « les utilisateurs » mais quel type,
quand. Plusieurs types distincts aux besoins différents : les traiter séparément. Noter la source (recherche,
connaissance du domaine, hypothèse) ; si c'est une hypothèse, la marquer et prévoir de la valider.

Puis travailler les besoins soulevés avec les garde-fous ci-dessus, et sonder les besoins cachés. Proposer la
technique qui colle : job stories par défaut, ODI si la mesurabilité compte, tâches principales pour une grande
base. Pas de séquence fixe.

Garder seulement le résidu : besoins priorisés avec niveaux de confiance, besoins révélés mais non priorisés
(pour qu'ils ne se perdent pas), trous (besoins probablement réels mais non fondés), contradictions entre types
d'utilisateurs. Seulement ce qui porte une décision.

Ces besoins sont les opportunités de `strategie.md`. S'ils sont surtout supposés, envisager
`comportement-observe.md` pour recueillir des preuves avant de bâtir une stratégie dessus.
