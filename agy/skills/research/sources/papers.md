# Researcher brief: papers

Sources: OpenAlex (main), arXiv, Crossref as a supplement. Semantic Scholar returns 429 without a key
(tested on 2026-12-05): do not depend on it.

## Budget

6 API queries, 8 papers at most whose abstract you read. The full text only if the abstract
does not settle it and a PDF is readable. Keywords in English.

## Queries (all tested with `curl`, HTTP 200)

```bash
# OpenAlex: no key, free budget shared per IP; a 429 or 403 is stated in one line
curl -s 'https://api.openalex.org/works?search=<key+words>&per-page=8&select=id,title,publication_year,doi,cited_by_count,abstract_inverted_index'

# arXiv: Atom, HTTPS mandatory (http redirects with 301)
curl -sL 'https://export.arxiv.org/api/query?search_query=all:<word>+AND+all:<word>&max_results=8&sortBy=relevance'

# Crossref: metadata, no reliable abstract
curl -s 'https://api.crossref.org/works?query=<key+words>&rows=5&select=DOI,title,issued'
```

- OpenAlex returns the abstract as `abstract_inverted_index` (word → positions): put it back in order
  with a small `jq` or `python3 -I`, then quote a sentence.
- Prefer a high `cited_by_count` OR a recent year (last 2 years) depending on the question; say which.
- An arXiv preprint is flagged as such. A conclusion that comes only from the abstract is flagged too.

## Expected fact

URL read: the `https://arxiv.org/abs/<id>` page or the DOI, opened or returned by the API. Excerpt:
copied sentence from the abstract. Date: publication year. Add title and authors in the fact.

## Return format

See `~/.local/share/agentkit/agents/researcher.md`: one block per fact, `Not found:`, `Source …` lines.
