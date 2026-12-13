---
name: conception
description: >-
  Use when the user arrives with a product or project idea ("j'aimerais un…",
  "ce serait bien d'avoir…", "je pense installer…"), or when a task needs a real
  design before anything is built (new project, feature that touches the
  architecture). Also loaded by cadrer for every task with a level from 0
  (trivial and clear: no question but the recap) to 3 (complex or vague: full
  design) - the simpler the task, the fewer questions. Every question goes
  through AskUserQuestion, never as an open question in chat — options built
  from what was read and best guesses, recommendation first. Vague idea:
  challenges it first (forcing questions, what already exists, premises, 2-3
  approaches). Then narrows down the need, plays each part back for
  confirmation, sizes the work, writes one design document checked by a fresh
  subagent, and builds nothing until l'utilisateur approves it.
---
# Conception : de l'idée au document de design

Fusion de deux sources : `/office-hours` de gstack (garrytan/gstack, MIT) pour passer une idée floue
au crible, et `brainstorming` de superpowers (obra/superpowers, MIT, Jesse Vincent) pour la conversation
de design. Binaires, télémétrie, profil « YC », compagnon visuel et chemins `docs/superpowers/` retirés.
Questions libres remplacées par `AskUserQuestion`, et nombre de questions dosé selon le niveau de la
tâche.

## Niveau : combien de questions

Lancé par `asif:cadrer`, le niveau arrive dans `args` (`niveau <N> : …`). Lancé seul (idée de projet),
le noter soi-même après l'étape 1, avec la même échelle que `asif:cadrer` étape 2 : clarté et complexité,
le plus haut des deux, le plus bas en cas de doute. Plus c'est trivial et clair, moins il y a de questions.

- **0 trivial et clair** : aucune salve. Rendre la main à `asif:cadrer` pour le récap (seul, faire le récap
  de `asif:cadrer` étape 3).
- **1 simple** : une salve, 1 ou 2 questions, seulement celles dont la réponse change le résultat. Pas
  de crible, pas de « C'est juste ? », pas de document.
- **2 moyen** : étape 3 en 2 à 4 salves, un seul « C'est juste ? » à la fin. Pas de crible ; pas de
  document sauf si l'utilisateur le demande.
- **3 complexe ou flou** : tout le skill. Crible (étape 2) si l'idée est floue, salves jusqu'à pouvoir
  prédire ses réponses, document et contrôle du constructeur.

Une réponse révèle plus de complexité que prévu : monter d'un niveau et le dire en une ligne. L'utilisateur
choisit « Pose-moi plus de questions » : même chose. Jamais descendre en cours de route sans qu'il le dise.

## Porte dure

Rien ne se construit avant que l'utilisateur approuve la description complète : dans le chat pour un petit
changement, le document pour un projet. Construire = écrire du code produit, échafauder, installer une
dépendance, créer un projet, lancer un skill ou un workflow d'implémentation. Lire et explorer restent permis.

Deux exceptions : L'utilisateur choisit « Démarre sans questions » (le skill s'arrête, dire en une ligne le choix
structurant pris : plateforme, langage), ou il accepte un spike (étape 3).

## Comment poser les questions (CRITICAL)

Toute question passe par `AskUserQuestion`. Jamais de question libre écrite dans le chat : L'utilisateur cerne
son besoin en choisissant, et garde le champ « Autre » pour répondre avec ses mots.

- Salves de 1 à 4 questions. Chaque salve tient compte des réponses d'avant ; autant de salves que nécessaire.
- 2 à 4 options par question, vraiment différentes (pas trois teintes de la même idée). Ta meilleure
  supposition en premier, avec « (Recommandé) » à la fin du libellé.
- Les options viennent de ce que tu as lu (code, dépôt, vault, paysage : open source, produits connus) et de tes
  suppositions. La `description` de chaque option dit ce qu'elle implique ou coûte.
- `header` court (12 caractères max), mots du métier ou de l'interface, pas les noms internes du code.
- Plusieurs réponses possibles (objectifs, plateformes, cas limites) : `multiSelect: true`.
- Choix qui se voit (mise en page, deux structures d'écran, schéma) : un `preview` sur chaque option.
- Réponse vague, ou « Autre » qui récite la convention (« scalable », « propre ») : une salve de relance
  plus précise, une fois, puis encore une fois.

## 1. Contexte (sans poser de question)

- Lire le CLAUDE.md du dépôt concerné, `git log --oneline -30`, le code touché, et ce qui existe déjà sur
  le sujet (dossier de stack, issue ouverte, note dans le vault, `Vault/idees/a-piocher/`, `docs/specs/`).
  Ce qui est écrit ne redevient jamais une question.
- Écrire en une phrase ce qu'il veut sans doute, avec une confiance en % (sous 70 %, ce qui manque).
  Les salves servent à faire monter ce chiffre.
- Tout ce qui compte est déjà dans la demande : ce n'est pas un travail pour ce skill, le faire.
- Niveau 1 ou 2 qui ajoute un outil, un service ou une dépendance : passe courte du paysage (étape 2,
  « Le paysage ») avant l'étape 3, et son tableau nourrit les options des questions.

Puis choisir le chemin selon le niveau : 3 et idée encore floue (on ne sait pas si ça vaut le coup,
ni quoi faire) : étape 2, puis 3 ; sinon directement l'étape 3, au nombre de salves du niveau.

À partir du niveau 2, la première salve contient, dans sa première question, une option « Démarre sans questions ».

## 2. Le crible (niveau 3 et idée floue seulement)

Première question : « Tu vises quoi avec ça ? », options : outil pour toi ou le NAS, projet client ou
payant, apprentissage, plaisir. Client ou payant = mode Exigeant ; le reste = mode Bâtisseur.

**Mode Exigeant.** Ces questions, en salves, chaque fois avec ta supposition comme option recommandée.
Sauter celles déjà répondues. Pas encore de produit : Q1 à Q3. Déjà des utilisateurs : Q2, Q4, Q5.
Pur outillage : Q2 et Q4.
1. Quelle est la preuve la plus forte que quelqu'un serait embêté si ça disparaissait demain ?
2. Que fait la personne aujourd'hui à la place, et combien ça lui coûte ?
3. Qui exactement ? Un humain nommé, son rôle, ce qu'il gagne ou risque.
4. Quelle est la plus petite version qu'elle utiliserait (ou paierait) cette semaine ?
5. L'as-tu regardée faire sans l'aider ? Qu'est-ce qui t'a surpris ?
6. Dans 3 ans, ce sera plus indispensable ou moins ?

Prendre position sur chaque réponse dans le chat, en une ligne, et dire quelle preuve ferait changer
d'avis. Interdit : « approche intéressante », « tu pourrais envisager… ». S'il s'impatiente : une
dernière salve avec les 2 questions les plus critiques, puis la suite.

**Mode Bâtisseur.** Mêmes salves, ton enthousiaste, options tirées de ce que tu imagines : à quoi
ressemble la version la plus cool ? le chemin le plus court vers quelque chose d'utilisable ? qu'est-ce
qui existe de plus proche ? la version 10 fois mieux ?

Dans les deux modes, si ses choix suivent la convention plutôt que son envie, relancer : « Si tu n'avais
à le justifier devant personne, tu voudrais quoi ? », avec 2 ou 3 options plus tranchées.

**Le paysage (état de l'art).** Voir comment le problème est déjà résolu ailleurs avant de proposer
une approche, avec la même rigueur que l'état de l'art de `tafat:interface` (plugin tafat, optionnel).

- *Profondeur* (la dire en une ligne au lancement) : passe complète ici, au niveau 3 (~20 min) ; passe
  courte (~5 min, open source seulement, sans sous-agent) aux niveaux 1 et 2 quand la tâche ajoute un
  outil, un service ou une dépendance (étape 1).
- *Open source* : avec des mots génériques (jamais le nom du projet) :
  `gh search repos … --sort stars`, awesome-selfhosted, images Docker, PyPI et npm.
- *Produits connus*, payants compris : comment les applis et services du domaine résolvent le même
  problème (page produit, documentation, article de comparaison). Un produit qu'on n'adoptera pas
  donne quand même une idée à prendre.
- Passe complète : un sous-agent par source (open source, produits), lancés ensemble, `model: haiku`,
  10 recherches au plus chacun, rapport de 15 lignes au plus, chaque lien recopié de la page lue.
- Rendre dans le chat un tableau court, une ligne par solution (6 au plus) : nom avec son lien (venu
  de la source, jamais deviné), ce qu'elle fait bien, ce qu'on lui prend ou pourquoi on l'écarte. Puis
  3 lignes : ce que tout le monde fait, ce qui est récent, pourquoi l'évidence pourrait être fausse
  ici. Une vraie découverte s'écrit « EUREKA : … ».
- Sujet avec un écran : ce tableau (le fonctionnel) reste ici ; l'état de l'art visuel s'y ajoute avec
  la phase 1 de `tafat:interface` (état de l'art du domaine, 3 directions), au moment de « Montrer plutôt que
  décrire ».

**Les prémisses.** Est-ce le bon problème ? Que se passe-t-il si on ne fait rien ? Quel outil déjà
installé (NAS, Hermes, skills) le résout en partie ? Une question par prémisse (salves de 4 au plus),
options « D'accord (Recommandé) », « Pas d'accord », et une variante corrigée si tu en vois une.
Reboucler tant qu'il n'est pas d'accord. « Comme tu veux » dans « Autre » est une délégation, pas un
accord : reposer la question en 2 options concrètes.

**Les approches.** 2 ou 3, dont une « minimale » (adopter tel quel) et une « idéale ». Les poser en une
question : une option par approche, la `description` donne effort S/M/L/XL, risque, ce qu'elle reprend du
paysage et ce qu'elle coûte ; la recommandée en premier. Rien d'autre avant son choix.

Approche choisie. Si l'usine du dépôt d'infra peut la faire seule : écrire le document (étape 5, partie
« Décision » seulement) et proposer une issue `ronde` (le robot de la ronde la code ; `veille` = simple note), sans la créer. Sinon, étape 3 sur l'approche
retenue.

## 3. Cerner le besoin

Partir d'un moment réel : « Dans quelle situation ça te servirait ? », avec en options 2 à 4 scénarios
que tu devines. Puis des salves sur le terrain à couvrir, sans le réciter comme une liste (sauter ce que
l'étape 2 a déjà réglé) : ce que c'est, à quoi ressemble la réussite, objectifs, non-objectifs,
anti-objectifs (ce qui serait un échec même si ça marche), ce qu'il a vu ailleurs, les détails qui lui
tiennent à cœur. Pour une tâche de code : pour qui, quel écran ou quelle commande, quel geste ou quelle
entrée ; cas limites (vide, erreur, hors ligne ou service injoignable, très gros volume, premier
lancement) ; plateformes visées (Mac, Windows, mobile, NAS, navigateur) ; ce qui est hors sujet ;
comment l'utilisateur saura que c'est réussi. Aux niveaux 1 et 2, seulement ce qui change le résultat.

- Comment c'est fait : tôt, une question à options sur les choix qu'il veut faire lui-même (plateforme,
  langage, bibliothèques) et ceux qu'il te laisse. Ce qu'il te laisse : un défaut sensé, dit en clair,
  noté comme ton choix. Projet existant : partir de ce qu'il utilise déjà.
- Couches d'un produit : quand une salve porte sur les besoins, la stratégie, le modèle conceptuel ou
  le parcours, lire le sous-guide de la skill `asif:produit` (`couches/<couche>.md`) ; les questions et le
  document restent ici.
- Repérage : quand regarder aiderait (code, fichiers, web), le proposer en option (« Va voir <ce que tu
  cherches> (Recommandé) » / « Pas besoin »).
- Penser large en privé : plusieurs idées, jeter les faibles et celles qui contredisent son pourquoi ;
  seules les bonnes deviennent des options.

Montrer plutôt que décrire, au moment où ça sert : `preview` sur les options pour un petit visuel ;
la skill `tafat:interface` (phase 1, directions à faire choisir) pour une interface (règle `front-design` de tafat ; sans tafat, propose les variantes en texte et en tableau), le style `tafat:visuel` pour un schéma ou un
parcours, puis la question à options sur ce qu'il a vu.

Spike : un essai jetable est souvent le moyen le moins cher d'apprendre ce qu'il veut. Le proposer en
option quand ça aide. Pas de tests ou presque, pas de plan, pas de relecture ; il reste marqué jetable,
et le garder est une nouvelle demande qui repasse par la porte dure.

**Rejouer au fur et à mesure** (niveau 3 ; au niveau 2, une seule fois à la fin). Dès qu'une partie est
comprise, la redécrire en arbres : une note du vault (thème du
sujet) avec un schéma mermaid par partie (ce que contient la chose, chaque parcours ou process), chaque
feuille assez fine pour être vérifiée (d'où vient la brique, ce qu'elle fait). Mêmes couleurs, même
légende et même `init` que les arbres déjà écrits dans le vault (départ noir, étape blanche, choix bleu,
nouveau violet, fusion orange, fin verte, arrêt jaune, non conforme rouge, boucle grise pointillée),
« ma supposition » sur ce que tu devines. Vérifier le rendu (`npx -y @mermaid-js/mermaid-cli@11.4.2`),
commiter, ouvrir la note dans Obsidian, et dire dans le chat seulement ce qui a bougé. Puis `AskUserQuestion` : « C'est juste ? »,
options « Oui, c'est ça (Recommandé) » et « Non, je corrige » (ou les deux suppositions les plus
fragiles en options). Une correction relance une salve sur le seul point corrigé.

Fin des salves quand tu peux prédire ses trois réponses suivantes ; si plusieurs salves n'y arrivent
pas, le dire.

## 4. Fin des salves

- Niveaux 1 et 2 : rendre la main à `asif:cadrer` pour le récap et le go (seul, faire le récap de
  `asif:cadrer` étape 3).
- Niveau 3 : document écrit (étape 5), puis un plan.

S'il grossit en route : s'arrêter, le dire, monter d'un niveau. Plusieurs projets indépendants : le
dire, faire choisir l'ordre en options, les concevoir un par un.

## 5. Le document

Un seul document, qu'un bon constructeur du domaine pourrait planifier sans revenir vers l'utilisateur. Un
registre de décisions, pas une transcription.
- **Décision** (si l'étape 2 a eu lieu) : problème, statu quo, pour qui, prémisses validées, approche
  retenue et pourquoi pas les autres, critère de réussite, le premier geste (une action vérifiable).
- **Design** : intention et pourquoi ; objectifs, non-objectifs, anti-objectifs ; contraintes ; les
  parties du comment que l'utilisateur a tranchées, telles qu'il les a tranchées ; ce qui est laissé au
  constructeur ; hors périmètre ; questions ouvertes.

Où : dans un dépôt, `docs/specs/AAAA-MM-JJ-<sujet>-design.md`, commité sur la branche de travail ;
sans dépôt, dans le vault dans `idees/` (une idée lancée y devient une note de design, son fichier de `a-piocher/` se supprime).

Contrôle du constructeur (partie Design présente) : avant de le montrer, lancer un sous-agent neuf
(`model: sonnet`) avec ce brief :

```
Tu es un <métier, ex. « ingénieur logiciel »> expérimenté. On te remet un document de design pour en
tirer un plan de construction. Tu ne pourras pas parler à son auteur.
Lis <chemin du document>.
Rends seulement les questions qu'il te faudrait encore pour bien planifier : les endroits où tu
devrais deviner et où une mauvaise supposition compterait. Pour chacune, la question et en quoi la
réponse change le plan, classées par importance. Ignore ce que le document laisse au constructeur,
ce que tu peux trancher toi-même et la forme. S'il ne reste rien d'important, réponds
« rien d'important ».
```

Prévenir l'utilisateur qu'un relecteur lit le document d'abord et que tu reviendras peut-être une fois.
Trier ses questions en trois tas :
- déjà répondu (conversation, projet) : mettre la réponse dans le document ;
- mineur (un constructeur sensé trancherait sans changer le résultat) : trancher, marquer « mon choix » ;
- à l'utilisateur (seul lui peut répondre et ça change le résultat) : une seule salve `AskUserQuestion`, le plus
  important d'abord.

Mettre le document à jour, puis le remettre avec la courte liste des choix que tu as faits, et une
dernière question : « On part là-dessus ? », options « Oui, vas-y (Recommandé) » et « Non, je corrige ».
C'est le seul tour de questions que le contrôle produit.

## 6. Après l'accord

Document approuvé : le plan. Agent `asif:planner` (plan pas à pas, fichiers, risques, tests), puis le chemin
de `agents.md` : worktree, tests, workflow `asif:livrer` pour 3 fichiers ou plus. Plus de questions jusqu'au
résultat vérifié (`autonomie.md`).

## Idées légères (facultatives, jamais un passage obligé)

- Couper ce qui n'est pas demandé avant de proposer (YAGNI).
- Niveau 3 : montrer le design par blocs courts et demander « C'est juste ? » bloc par bloc, plutôt qu'un
  document final d'un coup.
- Avant le contrôle du constructeur : relire le document vite (zones vides, contradictions entre
  sections, exigence ambiguë).
- Un objectif qui couvre deux sujets indépendants : proposer de le scinder en deux conceptions.

## Signaux d'alerte

| Pensée | Réalité |
|--------|---------|
| « Je pose juste la question dans le chat » | Toute question passe par `AskUserQuestion`. |
| « Je mets des options génériques » | Les options viennent de ce que tu as lu et deviné ; sinon il ne peut pas trancher. |
| « Je remplis avec des défauts sensés » | Bien, mais les dire. Un défaut jamais entendu ne peut pas être refusé. |
| « J'explique d'abord la méthode » | Lancer la salve. La méthode se voit toute seule. |
| « Il a dit "ok" » | Une délégation n'est pas un accord, et l'accord couvre seulement ce qui a été montré. |
| « Le spike marche, je construis dessus » | Le garder est une nouvelle demande. Retour à la porte dure. |
