# Brief researcher : papiers

Sources : OpenAlex (principale), arXiv, Crossref en appoint. Semantic Scholar renvoie 429 sans clé
(testé le 2026-12-05) : ne pas en dépendre.

## Budget

6 requêtes d'API, 8 papiers au plus dont tu lis le résumé. Le texte intégral seulement si le résumé
ne tranche pas et qu'un PDF est lisible. Mots-clés en anglais.

## Requêtes (toutes testées en `curl`, HTTP 200)

```bash
# OpenAlex : sans clé, budget gratuit partagé par IP ; un 429 ou 403 se dit en une ligne
curl -s 'https://api.openalex.org/works?search=<mots+cles>&per-page=8&select=id,title,publication_year,doi,cited_by_count,abstract_inverted_index'

# arXiv : Atom, HTTPS obligatoire (http redirige en 301)
curl -sL 'https://export.arxiv.org/api/query?search_query=all:<mot>+AND+all:<mot>&max_results=8&sortBy=relevance'

# Crossref : métadonnées, pas de résumé fiable
curl -s 'https://api.crossref.org/works?query=<mots+cles>&rows=5&select=DOI,title,issued'
```

- OpenAlex rend le résumé en `abstract_inverted_index` (mot → positions) : le remettre dans l'ordre
  avec un petit `jq` ou `python3 -I`, puis citer une phrase.
- Préférer `cited_by_count` élevé OU année récente (2 dernières années) selon la question ; dire lequel.
- Un préprint arXiv se signale comme tel. Une conclusion qui ne vient que du résumé se signale aussi.

## Fait attendu

URL lue : la page `https://arxiv.org/abs/<id>` ou le DOI, ouverte ou rendue par l'API. Extrait :
phrase du résumé recopiée. Date : année de publication. Ajouter titre et auteurs dans le fait.

## Format de retour

Voir `~/.local/share/agentkit/agents/researcher.md` : un bloc par fait, `Non trouvé :`, lignes `Source …`.
