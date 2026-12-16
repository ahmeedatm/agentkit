---
name: learn
description: >-
  Point d'entrée unique pour apprendre de ses erreurs, en intégrant la leçon aux
  règles existantes au lieu de l'empiler. CORRECTION : l'utilisateur corrige un
  comportement (« la prochaine fois… », « ne refais plus… », « règle pour tel
  agent… ») → la règle visée est réécrite, fusionnée ou supprimée, une ligne
  ajoutée seulement si rien ne la couvre. SESSION : retro d'une session, la
  courante ou une passée (« fais une retro », « qu'est-ce qu'on pourrait
  améliorer », « pourquoi tu t'es planté », « j'ai dû te corriger », « tu perds
  du temps à chercher ») → correctifs de l'environnement (règles, skills, hooks,
  workflows) classés par gravité, appliqués seulement après accord. JOURNAL :
  revue du journal de frictions des skills (« relis le journal », revue hebdo) :
  propositions seulement, rapport Markdown. RANGER : un fichier de règles est
  trop long ou se contredit (« fais le ménage dans mes règles ») → passe de
  fusion et de suppression.
---
# /agentkit:learn : apprendre de ses erreurs sans empiler

Choisir la portée d'après la demande. Sans indice : CORRECTION si l'utilisateur vient de corriger,
sinon SESSION.

## Où écrire une leçon

- **Comportement général** → la règle `~/.local/share/agentkit/rules/*/*.md` qui traite le sujet (agentkit la
  synchronise sur les autres machines). Aucune ne colle : `corrections.md` s'il existe.
- **Fait durable** (appareil, projet, chemin) → la note du vault concernée, selon son `CLAUDE.md`.
- **Erreur mécanique** (motif fixe, commande interdite, chemin) → hook ou script, pas une leçon.
- Jamais dans la mémoire automatique (`~/.claude/projects/*/memory`, `MEMORY.md`).

## Intégrer, pas empiler (CRITICAL)

Avant d'écrire, lire le fichier visé en entier et ranger chaque règle proche dans un de ces cas :

1. **Même idée** → réécrire cette règle pour qu'elle couvre aussi le nouveau cas. Pas de 2e ligne.
2. **Contredite** par la correction → la remplacer. La correction la plus récente gagne.
3. **Périmée** (outil retiré, chemin disparu, consigne remplacée, déjà portée par un hook) →
   la supprimer.
4. **Plus générale** que la nouvelle leçon et la couvre déjà → ne rien ajouter ; si elle a été
   transgressée, la rendre plus précise ou la remonter.

Ajouter une ligne seulement si aucun cas ne s'applique. Une règle = impérative, ≤ 140 caractères,
avec son « Pourquoi » court si le fichier en porte. Français. Jamais de secret.
Le fichier doit finir plus court ou de même longueur aussi souvent que possible : `rules/*/*.md`
est chargé à chaque message.

## CORRECTION

1. Identifier la cible (1 question seulement si vraiment ambigu).
2. Appliquer « Intégrer, pas empiler ».
3. Rendre compte : fichier touché, et pour chaque ligne `avant → après` (ou `supprimée`, `ajoutée`).
   Pas de validation préalable : la correction de l'utilisateur vaut accord.

## SESSION

Méthode complète (où chercher, familles de candidats, garde-fous) : `~/.local/share/agentkit/skills/learn/session.md`.

1. Session : celle désignée (id, date, sujet), sinon la courante = `.jsonl` le plus récent de
   `~/.claude/projects/<dossier-du-projet>/`. Session passée : `ls -t ~/.claude/projects/*/*.jsonl`,
   confirmer en citant son premier message.
2. Dispatcher l'agent `agentkit:session-analyst` sur le transcript.
3. Présenter les candidats par gravité (CRITIQUE, HAUT, MOYEN), 3 lignes chacun : ce qui s'est
   passé (citation), correctif exact (ligne à réécrire, supprimer ou ajouter), coût en contexte.
   Finir par ce qui n'a rien donné.
4. Appliquer candidat par candidat après accord, avec « Intégrer, pas empiler ».

## RANGER

1. Fichier désigné, sinon les `~/.local/share/agentkit/rules/*/*.md` du plus long au plus court.
2. Repérer doublons, contradictions et règles périmées (vérifier qu'un outil, chemin ou skill cité
   existe encore avec `ls` ou `grep`).
3. Proposer les fusions et suppressions, `avant → après`, puis appliquer après accord.

## JOURNAL

Fin d'exécution d'une skill : une action s'est répétée ou a coincé → `journal-skill "<skill>" "<friction>"` (une ligne, sans secret).
Journal : `${XDG_STATE_HOME:-~/.local/state}/agentkit/journal-skills.md`, lignes `- date | skill | friction`.

1. Lire les lignes indiquées par la consigne (sinon tout le journal), regrouper par skill et par friction qui revient.
2. Par groupe : correctif exact (règle ou skill à réécrire, `avant → après`, « Intégrer, pas empiler »), ou « rien à faire ».
3. Rapport Markdown seulement, classé par gravité. Aucune règle modifiée sans accord (`revue-journal.sh` lance cette portée).
