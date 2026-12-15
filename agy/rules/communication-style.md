---
trigger: always_on
---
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
    Définis par l'output style `designkit:visuel` (plugin compagnon designkit, optionnel).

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
