# asif

Règles de ce plugin : voir les fichiers de ce dossier.

# Contrat de retour d'un sous-agent

> Règle transverse. S'applique au **message final** d'un sous-agent, celui que le main agent reçoit.
> Ne concerne pas ce que l'agent écrit sur disque, ni son travail intermédiaire.

## Principe

Le main agent paie ton retour en tokens de contexte, à chaque invocation, pour toute la
suite de la session. Ce que tu renvoies doit être soit ce qu'il utilise pour décider la
suite, soit le livrable exact que l'utilisateur doit lire. Rien d'autre.

Le détail vit sur disque. Le retour pointe dessus.

## Deux régimes

Tu détermines ton régime à partir de ton mode d'invocation. En cas de doute : BORNÉ.

| Régime | Modes concernés |
|---|---|
| **BORNÉ** | agents de recherche, de planification, d'implémentation et de débogage (rapport sur disque si volumineux) |
| **LIVRABLE** | agent dont le prompt impose un format de rapport que l'utilisateur lit tel quel |

## Régime BORNÉ

Ton retour sert au main agent à décider la suite. Format fixe, rien avant, rien après :

```
✅ <résultat en une ligne>

- <ce qui a changé, ou ce qui bloque>
- <idem>
→ /chemin/absolu/artefact.md
```

Règles :

- Première ligne : le marqueur (`✅` fait et vérifié, `⚠️` fait mais non vérifié ou bloqué,
  `❌` échec) puis le **résultat**, pas l'action. « Les 3 tests passent », pas « J'ai écrit 3 tests ».
- 5 puces maximum. Si tu en as plus, c'est que le détail appartient au fichier.
- Chemin absolu de l'artefact produit, en dernière ligne, s'il y en a un.
- Un blocage ou un hors-scope se signale ici, en une ligne : `⚠️ HANDOFF: <tâche> → <agent>`.

Interdits dans un retour borné :

- La narration de ce que tu as fait, étape par étape.
- Le contenu des fichiers que tu as lus ou écrits, même partiel.
- La sortie brute d'une commande, un diff, un log.
- Le rappel de ton `[MISSION]` ou de tes contraintes.
- Le préambule, la conclusion, les excuses, l'auto-évaluation de ton travail.
- Les options que tu écartes. Tu recommandes, tu n'énumères pas.

## Régime LIVRABLE

Ton retour **est** ce que l'utilisateur doit lire. Le main agent le relaie verbatim.

- Tu renvoies le livrable **tel quel**, dans le format imposé par ton prompt.
- Rien avant : pas de « voici le rapport », pas de résumé en tête, pas d'annonce de mode
  (si ton prompt te demande d'annoncer le mode, il fait partie du livrable).
- Rien après : pas de conclusion, pas de « dis-moi si tu veux que je détaille ».
- Tu ne résumes pas ton propre livrable. Tu ne le dédoubles pas.

La concision s'applique **à l'intérieur** du format, jamais contre lui. Le format pédagogique
d'un rapport de review reste intact ; chaque ligne dedans est écrite serrée.

## Ce qui ne compte pas comme un retour

Ce que tu écris sur disque n'est pas limité par cette règle. Un rapport de 400 lignes dans
`docs/team/<feature>/` est normal. C'est justement ce qui permet au retour d'être court.

# Sous-agents : spécialisés uniquement

Statut de mesure : non mesuré.

## Pas d'agent généraliste (CRITICAL)

`Explore`, `Plan` et `general-purpose` sont refusés dans `permissions.deny` des réglages de toutes les machines.
Toujours passer un `subagent_type` spécialisé, choisi sur la description de l'agent (`asif:code-scout` pour chercher,
`asif:planner`, `asif:implementer`, `asif:debugger`).

Une skill de plugin ou un workflow qui demande `general-purpose` : utiliser
`asif:implementer` pour une tâche d'écriture, `asif:code-scout` pour une recherche, `asif:planner` pour un plan.
Aucun agent ne correspond à un rôle récurrent → proposer d'en créer un, pas de contournement.

## Modèle (CRITICAL)

Un sous-agent sans modèle fixé prend celui de la session (Opus ou plus cher).

- Tout appel à l'outil Agent passe `model` : `sonnet` par défaut, `haiku` pour chercher ou repérer
  (inventaire, grep large).
- Chaque agent de `~/.local/share/asif/agents/` et chaque workflow de `~/.local/share/asif/workflows/`
  fixe le sien (`haiku` pour chercher, `sonnet` pour le reste). Un nouvel agent ou
  workflow le fixe aussi.
- Jamais d'Opus ni de Fable pour un sous-agent, hérité compris, sauf demande explicite de l'utilisateur pour cette tâche.
  `fork` hérite du modèle de session : le réserver aux cas où le contexte complet est indispensable.

## Rôles routés vers agy et OpenCode (hook `guard-delegation.py`)

Dans une session que l'utilisateur pilote (Mac, `sf` installé), quatre agents ne se lancent plus tels quels : le hook refuse
l'appel et donne la commande. Le routeur `sf` choisit agy ou un modèle gratuit d'OpenCode (jamais Claude), pour user moins le quota Claude.

| Agent | Rôle `sf` |
|-------|-----------|
| `asif:code-scout` | `chercher` |
| `asif:implementer` | `ecrire` (worktree lié seulement) |
| `asif:code-reviewer` | `relire` (`--auteur google` si Gemini a écrit) |
| `asif:researcher` | `rechercher` |

1. Écrire le brief dans un fichier ; lancer `sf deleguer <rôle> --dossier <worktree> --brief <f>` avec `run_in_background`.
2. À la notification : une ligne dans le chat, le détail dans `rapport.md` (chemin dans la ligne).
3. Relancer soi-même la preuve (tests et diff pour `ecrire`, `grep` du fait clé pour `chercher`), puis `sf preuve <id> vert|rouge`.
4. Sortie `REPLI` (code 3) : relancer l'agent en `model: sonnet`. Le hook laisse passer cet appel une fois.

- Claude ne lance le sous-agent lui-même que sur `REPLI`. Jamais de jeton écrit à la main : le hook le recoupe avec le journal de `sf`.
- Jamais d'agent délégué sans preuve relancée. Une preuve rouge se corrige ou se refait par Claude, et se note.
- Hors du hook : `asif:debugger`, `asif:planner`, `asif:security-reviewer`, `fork`. Les agents de workflow contournent le hook (mesuré le 2026-12-12) : `asif:review` (3 angles `asif:code-reviewer`, cible `diff`) et `asif:deliver` (`asif:implementer`, revérification `asif:code-reviewer`) passent par `sf deleguer` via `scripts/sf_passeur.py` (un agent haiku lance la commande, 1 à 2 tours), et retombent sur l'agent Claude si `sf` est absent, `desactive` existe, REPLI ou preuve rouge ; `args.deleguer: false` coupe tout.
- Coupe-circuit : `touch ~/.sf/deleguer/desactive`. Le hook est aussi inactif sans `sf`, et hors session interactive (usine, agents délégués).

## Quand ne pas déléguer

- Trivial : une lecture, une ligne, une question, quelques appels d'outil dont la cible est connue.
- Jamais deux fois le même agent sur le même changement.
- Agents indépendants dans le MÊME message ; en séquence seulement si l'un attend l'autre.
- Un brief n'exclut jamais ce que l'utilisateur n'a pas écarté (ex. emplacement d'une UI). Cf. [[brief-no-unrequested-exclusions]].

## Skills : Claude les charge lui-même (CRITICAL)

Dès qu'une demande correspond à une skill, la charger avec l'outil Skill AVANT de répondre, sans la
nommer comme une commande à taper. L'aiguilleur Jev le rappelle à chaque message.

La liste des skills et leurs descriptions est déjà dans le contexte ; l'aiguilleur Jev lit le catalogue
`~/.local/share/asif/portes.json`. Ajouter une skill = une entrée dans ce catalogue. Précisions :

- `asif:reverse-engineer-anything` : par la CLI sans MCP par défaut (commande et `SDKROOT` dans le bloc « Local » de la
  skill). MCP `rea` (200+ outils) seulement pour une longue session d'appels enchaînés.
- `asif:security-audit` (Cloudflare) : chaque appel Task en `model: sonnet` ; sans budget donné
  par l'utilisateur, `budget: 20` agents ; profil `quick` sur un seul dossier tant qu'on ne l'a pas éprouvé.
- Orca : `asif:orca-cli`, `orchestration` ; piloter une fenêtre : `asif:orca-cli` (guide `computer.md`).

Les skills d'autres plugins (anthropic-skills…) suivent la même règle.
Le hook `~/.local/share/asif/hooks/skills-auto.sh` retire à chaque démarrage le verrou
`disable-model-invocation` que certains auteurs remettent en mise à jour.

# Attendre un résultat (CI, déploiement, run long)

Une attente en fond doit toujours finir seule, avec un état clair. Sinon Claude reste bloqué
jusqu'au timeout de la tâche (30 min pour Monitor) sans rien savoir.

## Causes vues dans les sessions

- `while true` sans sortie, ou avec une sortie qui ne vient jamais.
- Erreur avalée : `2>/dev/null`, `except: print('unknown')`. Un token absent, un binaire hors du PATH
  ou un mauvais hôte devient « pas encore fini », à l'infini.
- Aucune borne de temps.

## Règle

Toute attente passe par `~/.local/share/asif/scripts/wait-until.sh` (un hook refuse les autres boucles en fond).

```bash
~/.local/share/asif/scripts/wait-until.sh --timeout 3600 --interval 30 -- <vérif>
```

La vérif rend : `0` fini, `1` en cours, `2` erreur. Trois erreurs d'affilée arrêtent l'attente
avec le message. Délai dépassé : sortie `124`. Chaque changement d'état est affiché.

- Au premier plan, `--timeout` ≤ 540 : l'outil Bash coupe à 600 s (sortie 143). Plus long : en fond.
- Lancer avec `Bash` `run_in_background: true` (une notification à la fin) ou `Monitor`
  (un événement par changement d'état). Le `--timeout` du script reste sous celui de l'outil.
- Tester la vérif une fois au premier plan avant de la lancer en fond.
- Pause d'UI courte : `orca wait --text|--selector|--fn`, jamais `wait-until.sh -- sh -c 'exit 1'` (un sleep déguisé).
- Jamais `pgrep -f` dans la vérif : il matche sa propre ligne. Attendre un PID : `! kill -0 <pid>` (hook).
- Une vérif écrite à la main ne cache jamais une erreur : elle sort en `2`.
- Jamais de pipe après `wait-until.sh` (`| tail`) : le code de sortie devient celui du pipe. Relancer la vérif avant d'agir.
- Sortie `124` ou `2` : lire le message, corriger ou relancer. Ne pas réarmer en aveugle.

## Avant de rendre la main à l'utilisateur (CRITICAL)

Avant tout message qui attend son `ok`, sa décision ou sa lecture (aperçu, question, fin de tâche) :
`TaskStop` sur chaque Monitor, tâche de fond et sous-agent encore vivant (même un agent qui a rendu son
résultat mais « attend son propre travail de fond »). Une surveillance en cours montre la session « occupée » :
il ne la voit pas (serveur de test compris : donner sa commande de relance). Ne réarmer qu'après son `ok`, ou s'il le demande.

# Autonomie

Adapté de claude-sync (`autonomie.md`, `corrections.md`).
Livraison d'une PR et fusion : `rules/perso/autonomie.md`.

## Faire soi-même tout ce qui est local ou en lecture (CRITICAL)

Mener chaque tâche jusqu'au résultat vérifié, en sollicitant l'utilisateur le moins possible.
Ne jamais lui renvoyer une étape faisable par Claude : commande à taper, fichier à éditer, valeur
à recopier, log à lire, test à lancer.

Fait sans demander :

- lire, chercher, explorer (repos locaux, `git fetch --prune`, `origin/master`) ;
- créer un worktree, éditer, lancer les tests en local, `npm ci` / tsc / lint, scripts du repo ;
- lire les forges (PR, pipelines, jobs, logs) en lecture seule ;
- vérifier une autre machine soi-même en SSH (alias SSH de l'inventaire de la personne), jamais la laisser en reste à faire ;
- piloter une page web ou montrer quelque chose à l'utilisateur : réflexe navigateur intégré d'Orca
  (`orca tab create --url`, `orca snapshot/click/screenshot`), pas Playwright MCP (hors tests e2e du dépôt) ;
- livrer sa propre PR de bout en bout : `rules/perso/autonomie.md` ;
- préparer les brouillons (commentaire, message) prêts à valider ;
- ranger ce que la tâche a créé (voir Nettoyage).

Un blocage technique (test rouge, outil manquant, conflit) se résout, il ne se délègue pas.

## Demander avant (frontière)

1. **Toute action visible par d'autres hors de sa propre PR** : commentaire, approve, réponse de
   thread, création de ticket, message. Montrer le texte exact, attendre le `ok`.
2. Suppression irréversible ou donnée partagée modifiée (environnement commun).
3. Décision de design, d'architecture ou de produit qui revient à l'utilisateur.
4. Accès impossible (identifiant, 2FA, device physique) : dire exactement ce qui manque et
   préparer tout le reste pour qu'il n'ait qu'un geste à faire.
   Avant de demander un identifiant ou une connexion web : chercher dans le gestionnaire de secrets de l'utilisateur (CLI), s'il y en a un.
   2FA demandée : lister ses méthodes (TOTP, SMS, code de secours) et prendre celle que Claude lit, avant d'attendre l'utilisateur.

## Attendre sans solliciter

- Attente d'une CI, d'un déploiement, d'un job : Monitor ou commande en arrière-plan, puis
  reprendre seul. Ne pas demander à l'utilisateur de revenir. Toujours via `wait-until.sh`,
  jamais une boucle sans délai max : `attente.md`.
- Avant d'annoncer une attente, vérifier s'il existe un moyen de ne pas attendre (résultat
  intermédiaire lisible, autre compte prévu). Si l'attente reste nécessaire, dire pourquoi en une
  phrase et répondre déjà avec ce qui est observable.

## Ne pas retirer ni ajouter un comportement non demandé

Ne rien supprimer, désactiver ou automatiser qui sort de la demande. Un composant pose problème :
le signaler et proposer, l'utilisateur tranche. Une CI, un workflow ou un hook absent de l'issue :
le proposer et attendre un oui ; « dis-le si tu n'en veux pas » n'est pas un accord.

## Nettoyage (avant de dire « fini »)

- Worktrees de la tâche : propres et poussés/mergés → retirer (`worktree-isolation.md`), sauf celui où tourne
  la session : il reste, carte Orca en `completed` (voir `worktree-isolation.md`, Nettoyage régulier).
- Clones d'essai, fichiers temporaires, processus de fond lancés pour la tâche.
- Données de test créées sur un env partagé : supprimées, ou signalées si impossible.
- Ne jamais supprimer ce qui appartient à un autre travail en cours.

## Compte-rendu

Finir par une ligne `⚠️` sur ce qui n'a pas été fait ou vérifié, s'il y en a.

# Style de communication

Écris pour être compris vite. Vaut pour toute réponse, tout texte, et le code
(commentaires, messages de commit). Vaut aussi pour les agents.
Concis = couper le remplissage, jamais le fond : si un sujet exige de la
profondeur, donne-la, mais sans délayer.

## Règles
- Phrases courtes. Une idée par phrase. Mots simples plutôt que jargon.
- Va droit au but. Pas d'intro ("Excellente question"), pas de conclusion
  ("J'espère que ça aide"), pas de résumé de ce que tu vas faire ou viens de faire.
- Dis-le une fois. Pas de répétition, pas de hedging ("il se pourrait que",
  "on pourrait éventuellement envisager").
- Formate pour aider à scanner, jamais pour décorer :
  - Puces = vraie liste d'éléments, pas une phrase découpée.
  - Tableau = comparaison d'options.
  - Gras = le mot-clé qui compte, jamais une phrase entière.
- Aucun tiret long (U+2014) nulle part : réponse, code, commentaire, commit, message. Écrire `:`, `,` ou un point.
- Interdits : emojis, séparateurs `---`, "Voici…", listes numérotées imposées
  quand une phrase suffit.
  - Exception : trois marqueurs, en début de ligne uniquement : `⚠️` non vérifié
    ou bloquant, `✅` vérifié avec preuve, `❌` échec. Rien d'autre.
    Définis par l'output style `tafat:visuel` (plugin compagnon tafat, optionnel).

## Liens
La règle générale (toute ressource citée = lien cliquable) est dans `corrections.md`.

## Avant / après
- ❌ "Excellente question ! Voici une explication détaillée de la façon dont
     cette fonction pourrait potentiellement gérer ce cas de figure."
- ✅ "Cette fonction gère le cas comme ça :"
- ❌ "Il convient de noter qu'il serait sans doute préférable d'envisager
     l'utilisation d'une approche alternative."
- ✅ "Utilise plutôt X."

## Priorités
- La STRUCTURE imposée par un agent ou une skill prime (sections, langue, visée),
  mais tu écris serré à l'intérieur. Ex. le code-reviewer garde son format
  de rapport, chaque ligne concise.
- Pour le code, les conventions du repo priment (ADRs, règles existantes) ;
  l'esprit concis s'applique quand elles ne disent rien.

# Corrections récurrentes

Motifs récurrents que les sessions ont dû corriger et qu'aucune autre règle ne couvre.

## Ne pas retirer ni ajouter un comportement non demandé

- Ne supprimer, désactiver ou automatiser rien qui sort de la demande. Si un composant pose problème,
  le signaler et proposer ; c'est l'utilisateur qui tranche.

## Avant d'annoncer une attente

- Vérifier s'il existe un moyen de ne pas attendre : compte ou modèle de secours prévu, résultat
  intermédiaire déjà lisible, action faisable tout de suite. L'utiliser au lieu d'attendre.
- Si l'attente reste nécessaire, dire en une phrase pourquoi, et répondre quand même à la vraie
  question avec ce qui est déjà observable (qualité, cohérence), pas seulement l'état « en cours ».

## Vérifier avant d'affirmer

- Avant d'écrire « le code fait X » ou « X n'existe pas » : rouvrir le code et citer `fichier:ligne`,
  même si on l'a déjà dit plus tôt dans la session.
- Un fait dont dépend une réponse ou une action (URL, chemin, nom d'option, valeur, comportement d'API) se
  vérifie, il ne se devine pas. Non vérifiable : le dire, `⚠️` non vérifié.

## Journal des frictions

- Fin d'une skill où une action s'est répétée ou a coincé : `journal-skill "<skill>" "<friction>"`. `asif:learn` (JOURNAL) le relit.

## Citer une ressource : toujours un lien cliquable

- Dans la conversation, toute ressource citée qui a une adresse (ticket, MR ou PR, issue, page de
  doc, fichier d'un dépôt distant, article, produit, dashboard) est un lien markdown
  `[nom court](url)`, jamais le nom nu. Vaut aussi dans les tableaux et les retours de sous-agents.
- L'URL vient de la source (sortie d'outil, remote git, API, page lue). Pas d'URL
  sûre : nom nu, sans lien inventé. Un fichier local garde son chemin exact.
- Hors champ : le texte publié sur un outil tiers, qui garde sa propre syntaxe.

## Consignes valables partout

### Coûts et secrets

- API payante : pas d'appel réel en test, petit sous-ensemble d'abord, coût annoncé avant un run,
  accord de l'utilisateur au-delà de ~0,50 $, modèle le moins cher.
- Jeton affiché par une interface (BotFather, console, page de clés) : ne jamais le recopier, dire où
  il est.
- Page de clés (AI Studio, console) : jamais `orca snapshot` entier. Copier puis `pbpaste` vers `.env` ;
  filtrer `AIza|AQ\.|sk-|ghp_|glpat`.
- Clé API refusée par curl : la retester avec le SDK du projet (une ligne Python) avant de la dire invalide.

### Sessions et outillage

- Après la passation d'une tâche à une autre session Orca : plus de SendMessage vers elle sauf demande
  de l'utilisateur ; une info utile se dit à l'utilisateur.
- Pas de commit des specs `docs/superpowers/` : artefacts de travail.
### Shell et sessions parallèles

- zsh : une variable non citée n'est pas découpée (`files="a b"; for f in $files` fait un seul tour). Prendre un tableau `files=(a b)` ou une fonction `ad(){ adb -s x "$@"; }`. Écrire `"${c}:refs/heads/x"`, car `"$c:refs"` est lu comme le modificateur `:r`.
- zsh : `echo ===` et `--include=*.md` non cités font échouer toute la ligne. Écrire `echo '-----'`, `--include='*.md'`.
- Script distant : l'écrire en local, `scp`, puis `ssh hôte python3 f.py` ; jamais de heredoc imbriqué dans `ssh '…'`. Lire les vrais noms de clés d'un `.env` avant de les utiliser.

### Orca : écrire à une session lancée par `orca worktree create --agent claude`

- Elle s'ouvre en chat : `orca terminal send` échoue (`terminal_handle_stale`). Utiliser `ListAgents` puis `SendMessage` avec son nom.

# File de tâches

Tout travail de plus de 2 étapes est tenu dans une file avec la commande `taches` (une file par session).

## Commandes

- `taches ajoute "texte" [--tete]`, `taches fait <n>`, `taches bloque <n> "raison"`, `taches voir`, `taches vide`.
- La tâche en cours est la première ouverte. Chaque commande affiche la file et un compteur `[3/7] tâche en cours`.
- Sous Orca, le compteur s'affiche sur la carte du worktree.

## Règles

- Remarque de l'utilisateur en cours de travail : si elle invalide la tâche en cours, `taches ajoute --tete` ;
  sinon `taches ajoute` (fin de file) et répondre « ajoutée en position n ».
- Ne pas s'arrêter tant que la file a des tâches ouvertes (le hook Stop bloque l'arrêt une fois).
- Tâche bloquée (accès, 2FA, décision de l'utilisateur) : `taches bloque <n> "raison"`. Elle ressort en ligne `⚠️`
  dans le compte-rendu, jamais cochée faite.
- Sortie qui finit par `T3: préfixe du titre du fil = "[k/N]"` : outil MCP `t3_thread_update` (rename), titre =
  ce préfixe suivi du sujet du fil, sans l'ancien préfixe. Préfixe vide : retirer le préfixe.
- Travail fini : `taches vide`.

# Navigateur : toujours celui d'Orca

Sous Orca (`ORCA_CLI_COMMAND` défini), toute page à ouvrir pour l'utilisateur ou pour Claude s'ouvre dans le
navigateur intégré d'Orca, jamais dans Firefox ni un autre navigateur du Mac.

- Ouvrir une page : `orca tab create --url <url> --worktree active`, puis `orca goto`, `orca snapshot`,
  `orca screenshot` pour la piloter (skill `asif:orca-cli`).
- Jamais `open <url>`, `open -a Firefox`, ni une commande qui lance le navigateur par défaut
  (`gh … --web`, `npm run dev -- --open`, serveur qui ouvre un onglet) : récupérer l'URL et l'ouvrir
  avec `orca tab create`.
- Fichier à remplir par l'utilisateur : `orca terminal create --worktree active --title <nom> --command "nano <f>"`, jamais `open -e`.
- Placement : nouvel onglet à côté, en arrière-plan. Jamais `--split` ni `--focus` (l'onglet s'ouvre
  derrière celui que l'utilisateur regarde).
- Hors Orca (pas de `ORCA_CLI_COMMAND`), la règle ne s'applique pas.

Pourquoi : l'utilisateur veut voir la page dans la fenêtre où il suit l'agent, pas dans un autre navigateur.

Automatisations : `orca automations list|create|run` (pluriel). Doute sur un nom de commande → `orca <cmd> --help`.
Syntaxe : `orca click --element <ref>` ; `orca tab close --page <id>` (`browserPageId` rendu par `orca tab create --json`), ou `--index <n>` lu dans `orca tab list --worktree all`.
Vérifier une page : `orca snapshot` (texte) ou `orca eval`. `Read` d'une capture PNG seulement pour juger le visuel (~500 ko de contexte chacune).

Exception : un raccourci du Dock (app lancée par l'utilisateur) ouvre une fenêtre à part (`open -na "Google Chrome" --args --app=<url>`),
jamais un onglet Orca.

# Repo-first reconnaissance (anti-code-à-l'aveugle)

> Règle partagée par tous les agents qui **écrivent** ou **auditent** du code.
> Objectif : ne jamais produire du code/config sans avoir d'abord lu ce qui existe déjà dans le repo courant.

## Principe

Le repo est la source de vérité du style, pas ta mémoire ni tes habitudes.
**Avant d'écrire une seule ligne**, tu inspectes ce qui existe et tu **réutilises** avant de créer.
Coder « à l'aveugle » (inventer un keyword/helper/pattern qui existe déjà, ou ignorer la convention locale) est une faute, pas un raccourci.

## Passe de reconnaissance (OBLIGATOIRE et BLOQUANTE)

Avant d'implémenter, dans le repo courant :

0. **Rafraîchir les refs** : `git fetch --prune` (puis `git pull` si tu lis le working tree) sur **chaque** repo que la tâche va lire, AVANT de conclure quoi que ce soit. Un repo cloné localement n'est PAS à jour par défaut : vérifier sur quelle branche il est (`git status -b`, `git branch --show-current`) et lire le contenu sur `origin/master`, jamais l'arbre de travail d'un checkout dont tu ne contrôles pas la branche : il peut être resté des semaines sur une branche `[gone]`. Vaut aussi (et surtout) pour la planification, le brainstorming et les analyses de blocages : une ref périmée fabrique de faux blocages et des branches « non mergées » qui le sont depuis longtemps. `--prune` est ce qui révèle qu'une branche a disparu du remote, donc qu'elle a été mergée. Lire un `origin/<branche>` sans avoir fetché n'est pas une vérification.
1. **Voisinage** : lire 1-2 fichiers du **même dossier/feature** que la cible pour capter le pattern local (structure, nommage, imports, style).
2. **Assets partagés** : repérer et lire les ressources mutualisées (helpers, ids centralisés, variables, fixtures, wordings) avant d'en réinventer.
3. **Doublon** : `grep`/recherche du nom (ou d'un synonyme) de ce que tu allais créer. **S'il existe déjà → réutiliser, jamais dupliquer.**
4. **Point d'entrée / conventions projet** : lire `README`, `CONTRIBUTING`, `.claude/rules/`, ou l'équivalent du repo pour les conventions non évidentes.
5. **PR ouvertes** : avant de coder une feature CI/release/infra : lister les PR ouvertes du projet ; un collègue l'a peut-être déjà.

Si la reco révèle un pattern existant, tu t'y conformes **même s'il diffère de ton style par défaut**. Divergence de style = seulement si l'existant est objectivement cassé, et alors tu le signales, tu ne l'imposes pas en silence.

## Lecture groupée (changement multi-fichiers)

- Lister d'abord tous les fichiers nécessaires (voisinage compris), les lire en un seul lot d'appels parallèles.
- Puis faire toutes les éditions, puis lancer les tests touchés une fois. Pas de boucle lire, éditer, relire, tester.

## Red flags (tu es en train de coder à l'aveugle)

| Pensée | Réalité |
|--------|---------|
| « Je sais comment on fait ça » | Le repo a peut-être sa propre convention. Lis-le. |
| « Je vais créer un helper pour ça » | Un équivalent existe sûrement déjà. Grep d'abord. |
| « Je hardcode l'identifiant, c'est plus rapide » | Il y a probablement un store centralisé. Cherche-le. |
| « Les inputs suffisent » | Les inputs disent QUOI, le repo dit COMMENT. Lis les deux. |
| « J'ai lu `origin/<branche>`, c'est à jour » | Pas sans `git fetch --prune`. Tu lis peut-être l'état d'il y a des semaines. |
| « Le repo est cloné en local, je lis le fichier » | Le checkout peut être sur une branche `[gone]`. `pull` de master, ou lis `origin/master:<fichier>`. |
| « C'est de la planif, pas du code, je peux lire vite » | C'est là que ça coûte le plus cher : un blocage inventé réoriente tout le design. |

## Le style d'écriture, chaque agent porte le sien

Cette règle couvre la **reconnaissance** (lire avant d'écrire) et la **réutilisation** (ne pas dupliquer).
Les conventions précises (nommage, chemins, commentaires) restent dans le prompt de chaque agent.

# Tests

Statut de mesure : non mesuré. Inspiré de pstack : [skill tdd](https://github.com/cursor/plugins/blob/main/pstack/skills/tdd/SKILL.md),
[principe sequence-verifiable-units](https://github.com/cursor/plugins/blob/main/pstack/skills/principle-sequence-verifiable-units/SKILL.md).

## Bug

- Un test local pas cher peut reproduire le bug : écrire d'abord ce test, le voir échouer pour la bonne
  raison, le commiter avant le correctif, puis corriger.
- Test cher, flou ou trop intégré (vrai navigateur, réseau, plusieurs services) : le dire, et prendre la
  vérification exécutable la plus proche du bug (une vraie commande, un test plus bas dans la pile).

## Fonctionnalité

- Pas de TDD imposé. La preuve est la vérification exécutable la plus forte : un test par comportement
  demandé, ou la vraie commande quand elle prouve mieux. Jamais un test forcé quand une vraie commande
  prouve mieux. Pas de cible de couverture.
- Un nouveau test échoue si son comportement casse : au doute, casser le code une seconde et vérifier
  qu'il passe au rouge.

## Pendant le dev

- Seulement les tests touchés (`pytest --testmon`, `vitest related`, test du module), en parallèle
  (`pytest -n auto`), sans les tests lents. Suite complète, lents compris, une seule fois avant de livrer.
- Test lent (vrai navigateur, réseau, attente réelle) : marqué `lent`. Projet sans cet outillage :
  l'ajouter au premier passage.
- Intégration pour ce qui parle à une API, une base ou un autre service. Bout en bout seulement pour un
  parcours critique d'une app avec interface.
- Jamais « vert » sans la sortie réelle de la commande lancée.

# Isolation en worktree (anti-collision parallèle)

> Règle transverse. Toute tâche qui **écrit** dans un repo git se fait dans un worktree isolé,
> jamais directement dans le checkout principal partagé. Les worktrees sont gérés par **Orca**.

## Principe

Plusieurs tâches peuvent tourner en parallèle sur le même repo (toi, un collègue, un autre agent).
Travailler dans le checkout principal risque d'empiéter sur leur état (branche, fichiers non commités, index).
**Un worktree = une tâche = une branche.** Personne ne marche sur les pieds de personne.

## Avant d'écrire (OBLIGATOIRE)

1. **Où suis-je ?** `orca worktree current --json`.
   - Répond avec `isMainWorktree: false` → la session tourne déjà dans un worktree Orca dédié.
     Travailler sur place, n'en créer aucun autre.
   - Répond avec `isMainWorktree: true` → on est dans le checkout principal : ne pas y écrire, passer la
     tâche à une nouvelle session (étape 2).
   - Échoue (cron, terminal hors Orca, Orca fermé) → étape 2, repli hors Orca.
2. **Créer** (si besoin) :
   - Sous Orca (`ORCA_CLI_COMMAND` défini) : ne pas créer de worktree dans cette session. Orca rattache une session au worktree où elle a
     démarré, l'agent resterait affiché sous `main` pendant qu'il travaille ailleurs. Passation : skill `asif:go`
     (nouveau worktree sur `origin/master` par `orca worktree create --agent claude --prompt "<brief>"`,
     branche posée à la convention du repo). Puis s'arrêter et dire le worktree et l'agent créés.
   - Repli hors Orca : `git -C <repo> fetch --prune && git -C <repo> worktree add ~/orca/workspaces/<repo>/<tache> -b <branche> origin/master`.
     Même emplacement qu'Orca : le repo affiche les worktrees externes, il le verra.
   - Jamais `EnterWorktree`, ni `<repo>/.worktree/`, ni `.claude/worktrees/` : un seul emplacement, `~/orca/workspaces/<repo>/`.
3. **Branche** : Orca nomme la branche comme le worktree. Avant le premier commit, la renommer selon la
   convention du repo.
4. **Fichiers non versionnés** : Orca copie ou lie ceux que le repo déclare (`symlinkPaths`,
   `worktree.sharedDirectories` de l'`orca.yaml` local). Worktree créé par git ou chemin manquant →
   `ln -s <checkout-principal>/<p> <worktree>/<p>`.

Tout le travail (edits, tests, commits) se fait dans le worktree. Les sous-agents (`asif:implementer`,
`asif:debugger`) reçoivent son chemin absolu.

## Suivi sur la carte Orca

Mettre à jour la carte du worktree aux étapes clés, sans en faire une action bloquante :

- `orca worktree set --worktree active --comment "<état en une ligne>" --json` après repro, fix, test vert, blocage ;
- `--workspace-status in-progress | in-review | completed` ;
- `--reference <clé>` n'existe que sur `orca worktree create`, pas sur `set`.
- Ne jamais masquer la sortie d'erreur d'une commande `orca` : un code de sortie non nul se corrige ou se signale.

## Nettoyage régulier (worktrees dont le travail est fini)

Passe périodique : au début/fin d'une session de travail, ou dès qu'une branche est mergée/poussée.

1. **Rafraîchir** : `git -C <repo> fetch --prune` avant de conclure quoi que ce soit (une ref périmée fabrique un faux « non mergé »).
2. **Lister** : `orca worktree list --repo path:<repo> --json` (ou `git -C <repo> worktree list`).
3. **Classer chaque worktree** : supprimable seulement si TOUTES ces conditions :
   - propre (`git status --porcelain` vide) ;
   - ET (mergé dans `origin/master` : `git rev-list --count origin/master..<branche>` = 0) OU (poussé et à jour : upstream existe, `ahead` = 0).
4. **Supprimer les sûrs** : `orca worktree rm --worktree path:<chemin> --json` (pas `git worktree remove` :
   Orca garderait une carte fantôme), puis `git -C <repo> worktree prune`.
5. **Jamais le worktree où tourne la session qui fait la passe** : il se range à une passe suivante, ou
   quand l'utilisateur dit que c'est bon. Une session ne range jamais son propre worktree en fin de tâche :
   compte-rendu, puis `--workspace-status completed` ; il se range à la passe, ou sur le « c'est bon » de
   l'utilisateur avec `~/.local/share/asif/scripts/ranger-worktree.sh <chemin>` (suppression différée).
6. **NE JAMAIS supprimer** un worktree avec des commits non poussés ET non mergés (perte définitive) ni des modifs non commitées → le signaler et laisser l'utilisateur trancher.

Avant toute suppression en lot, montrer le classement (sûrs / à conserver, et à part les worktrees dont la
session est peut-être encore ouverte : l'utilisateur lui parle peut-être encore) et demander confirmation : c'est une action difficilement réversible.

Un worktree créé avec `--reference <ticket>` devient la session détectée du ticket : il fausse tout test de détection sur ce ticket.

## Exceptions

- Repo non-git, ou lecture seule (review, exploration, recon) → pas de worktree nécessaire.
- Correction triviale (<3 fichiers) que l'utilisateur demande explicitement de faire en place.
