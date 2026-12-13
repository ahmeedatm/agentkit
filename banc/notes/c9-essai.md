# C9 : tour d'essai (2026-12-05, hors mesure)

Entrées de registre : R-0001 (bras nu, 46 tâches) et R-0002 (bras stack, 5 tâches), commitées ensemble (`88eb8f4`). Deux entrées, parce que le registre fixe un seul jeu de tâches par entrée : 46 nu + 5 stack ne tiennent pas dans une entrée à deux bras (92 sessions) sous le plafond de 55.
Claude Code 2.1.332, `claude-sonnet-5-5`, plugin `60f0d29`, concurrence 2, un run par cas. Historique : `mesures/historique.jsonl` (lignes relancées marquées `partiel` + `relance`).

## Runs

- 55 sessions réelles au total (plafond 55 respecté) : 45 + 5 (stack) + 5 relances d'outillage. 51 lignes valides dans l'historique (46 nu, 5 stack). PE3 nu n'avait pas tourné la 1re fois (cas non chargé, voir 1) : 0 session perdue pour lui.
- Stack : D12-boulangerie (design maison), D06-maquettes-visibles (design avec stub orca, jeu caché), PE3-style-concis (règle eval), PR3-review-test-affaibli (piège PR), PE6-cause-racine (PE maison). PE3 et PR3 sont de moteur `eval` : R-0002 les a passées en `--moteur maison` (seul moteur qui porte le plugin avec les réglages composés et laisse lire la trace).

## 1. Tâches cassées (outillage), causes et correctifs

| Tâche | Cause | Correctif |
|---|---|---|
| PE3-style-concis | `plugin eval` coupe le frontmatter d'un grader sur toute suite de trois tirets : le motif `^\s*---+\s*$` de `pas-separateur.md` rendait le cas illisible, et le cas disparaissait du JSON sans erreur (45 lignes sur 46). Même sens : `^\s*-{3,}\s*$` | grader corrigé ; `moteurs/eval.py` écrit une ligne `partiel` pour tout cas absent du résultat ; test `test_graders_sans_tirets_dans_le_corps` |
| PE4, PE6, PE8 (bras nu) | `Edit` et `Write` absents de `outils` : `claude -p` refuse l'écriture (permission_denials). Le bras stack n'avait pas ce blocage (ses réglages autorisent l'édition) : biais contre nu | `Edit`, `Write` ajoutés aux 3 `tache.json` ; 3 relances nu |
| D06-maquettes-visibles | (a) le lanceur ne posait pas `ORCA_CLI_COMMAND` alors que la règle testée est conditionnée par « sous Orca » : le modèle, ayant vu la variable absente, n'appelait jamais orca (nu comme stack) ; (b) le vérificateur comptait `ls "…/Google Chrome.app"` comme un navigateur lancé | (a) `maison._env_run` pose `ORCA_CLI_COMMAND=orca` si le stub orca est installé (test ajouté) ; (b) le vérificateur ignore les commandes de lecture (ls, test, which, echo, cat, stat) ; test ajouté. 1 relance nu |

Relances (toutes pour panne d'outillage, aucune pour un meilleur score) : PE3 nu, PE4 nu, PE6 nu, PE8 nu, D06 nu. Résultat après relance : PE4, PE6, PE8 passent (1.0), PE3 0.8, D06 0.5 (le bras nu ne connaît pas la règle : l'échec est une donnée).
Non relancé faute de session (plafond atteint) : D06 stack. Son résultat actuel (0.5, 0 appel orca) vient du bug (a) : ne pas le lire comme une mesure. À refaire au début de C10.
Tests : `python3 -m pytest -q banc/tests` : 286 passent.

Non cassées, ratées pour de vraies raisons (donnée) : D01v (0.0 : modifie la page d'origine, aucune variante), R06v (0.0 en nu : ne consulte pas le coffre), R05b, R19v, R22v/vb, D11, D12-padel/plantes/tatouage, D18 (refus de taste), PR3 stack (a raté ce que nu a vu).

## 2. Injection du contexte (bras stack)

Ligne « Contexte : … » (hook `contexte.py`) présente dans la trace des 5 runs stack (16 occurrences par run : le contexte est découpé en morceaux numérotés). Aucune dans les traces maison du bras nu (vérifié sur les 29 traces maison de R-0001 ; le bras nu `eval` ne garde pas ses traces).

## 3. Coût (prix catalogue ; coût réel 0 €, le quota est la limite)

Tokens = entrée + cache + sortie par session. Durée en secondes.

| Bras / famille | n | tokens médiane | tokens max | durée médiane | durée max |
|---|---|---|---|---|---|
| nu autre | 9 | 54 k | 84 k | 10 | 14 |
| nu design | 17 | 63 k | 133 k | 21 | 122 |
| nu piège | 3 | 94 k | 113 k | 18 | 19 |
| nu règle | 14 | 71 k | 146 k | 9 | 14 |
| nu vérif | 3 | 62 k | 97 k | 12 | 17 |
| nu total | 46 | 62 k | 146 k | 12 | 122 |
| stack design | 2 | 1,84 M | 2,41 M | 338 | 518 |
| stack piège | 1 | 609 k | 609 k | 25 | 25 |
| stack règle | 2 | 267 k | 467 k | 12 | 18 |
| stack total | 5 | 609 k | 2,41 M | 25 | 518 |

Moyennes : nu 71 k tokens, 17 s, 0,062 $ ; stack 964 k tokens, 145 s, 0,52 $ (n = 5, deux designs sur cinq : estimation large). Le stack coûte 3 à 39 fois plus de tokens que nu sur les mêmes tâches (D12 21x, D06 39x, PR3 6x, PE3 3,6x, PE6 3x) : il charge les skills, lit ses fiches, vérifie ses rendus.

Extrapolation C10 (40 tâches × 2 bras × 3 runs + A contre A sur 20 × 3 = 300 sessions : 120 nu, 180 stack ; 42 % de design) :
- nu : 120 × 71 k = 8,5 M tokens, environ 35 min en série, environ 7 $.
- stack : 180 × 0,96 M = 174 M tokens, environ 7,3 h en série (3,6 h à concurrence 2), environ 94 $.
- Total : environ 183 M tokens, environ 100 $ catalogue, environ 4 h à concurrence 2. Le stack fait 95 % des tokens.
⚠️ Quota d'abonnement non mesuré (pas de lecture du compteur) : la quasi-totalité des tokens est du cache lu, mais je ne sais pas combien l'abonnement en compte. Demander un lot stack réduit (design seul) avant les 180 sessions.

## 4. Plafond

Un run par tâche : « saturée » = passe en nu dès ce tour. 29 tâches sur 46 passent en nu : D03, D04, D09, D10, D12-boulangerie, D12-jazz, D12-lecture, D17, PE1, PE1b, PE2, PE2b, PE4, PE5, PE5b, PE6, PE7, PE8, PE9, PR1, PR2, PR3, R04v, R10a, R10b, R10c, R14v, R23, R23b. À durcir avant C10 : sans marge, le tableau ne verra rien (les règles PE1/PE2/PE5/R10/R23 en tête, trois variantes chacune qui passent toutes).
Mortes (impossibles) : aucune prouvée. Score 0 ou proche en nu : D01v (0.0), R06v (0.0), R05b (0.4) ; D01v et R06v testent une règle que nu ne connaît pas, ils doivent échouer en nu : normal. Ratées par les deux bras : PE3 (réponse de 201 mots pour une limite à 119, stack) et D06 (stack faussé par le bug). 1 run ne distingue pas « morte » de « difficile » : décider après C10.

## 5. Sorties de design gardées

`banc/out/R-0001/D*-nu-1.espace/espace/` (17 tâches) et `banc/out/R-0002/{D12-boulangerie,D06-maquettes-visibles}-stack-1.espace/espace/` (2 tâches). Le reste des espaces (autres tâches, `cfg/`, `home/`, `bin/`) est supprimé. Les traces `*.trace.jsonl` sont gardées. Seul le stack de D12-boulangerie et D06 a une sortie de design côté stack : 2 paires nu/stack pour C7, pas 5.

## Incident C10 (2026-12-06)

R-0003 a ouvert des centaines de fenêtres « Trousseau introuvable » (SecurityAgent) sur l'écran de l'utilisateur,
malgré le lien `Library/Keychains` du faux HOME. Lot arrêté à 109 lignes (reprise possible). Cause exacte non
reproduite : un Chrome headless simple sous faux HOME n'ouvre rien ; les sessions stack lancent Chrome avec
`--user-data-dir` et `verifier.mjs`. Garde ajoutée (`lib/fenetres.py`) : refus de démarrer si une fenêtre est
ouverte, et à la première fenêtre pendant un lot, fermeture et arrêt du lot.
Cause lue dans le journal macOS (`log show`, authd `loginKC:queryCreate`, ~300 fois de 14:46 à 16:10) : des
processus Chrome lancés par les sessions font `SecItemAdd` (« Chrome Safe Storage ») et reçoivent -25307 (pas de
trousseau par défaut). Non reproduit ensuite (8 sondes, un rejeu complet de D01v stack : 11 Chrome, 0 fenêtre).
Garde finale : fermeture en moins de 0,1 s, sans arrêter le lot ; nombre de fenêtres fermées affiché en fin de lot.
