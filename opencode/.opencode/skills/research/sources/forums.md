# Brief researcher : forums

Sources : Hacker News (principale), Reddit (souvent bloqué).

## Budget

6 requêtes, 5 fils lus, 10 commentaires cités au plus.

## Hacker News (Algolia, testé le 2026-12-05 : HTTP 200)

```bash
curl -s 'https://hn.algolia.com/api/v1/search?query=<mots>&tags=story&hitsPerPage=8'
curl -s 'https://hn.algolia.com/api/v1/search?query=<mots>&tags=comment&hitsPerPage=8'
curl -s 'https://hn.algolia.com/api/v1/items/<objectID>'    # fil entier avec commentaires
```

- Les hits donnent `title`, `url`, `points`, `num_comments`, `objectID`, `created_at`.
- L'URL à citer est `https://news.ycombinator.com/item?id=<objectID>`, ouverte via `items/<id>`.
- Un commentaire est une opinion, pas une preuve : le fait dit « un commentateur affirme ». Préférer
  les fils à beaucoup de points et de commentaires, et dire quand l'avis est isolé.

## Reddit

Testé le 2026-12-05 depuis ce Mac : `www.reddit.com/…/search.json` rend 403 (User-Agent générique ou
navigateur), `old.reddit.com` rend une page HTML « Welcome to Reddit » et non du JSON, `oauth.reddit.com`
403. Tente UNE requête :

```bash
curl -sL -A 'research-script/1.0' 'https://www.reddit.com/r/<sub>/search.json?q=<mots>&restrict_sr=1&limit=8'
```

Refus (403, 429, HTML au lieu de JSON) : une ligne `Source reddit : refusé (<code>)`, puis une seule
WebSearch `site:reddit.com <mots>` et WebFetch des fils trouvés si la page s'ouvre. N'insiste pas.

## Fait attendu

URL lue : le fil ou commentaire ouvert. Extrait : phrase du message, mot pour mot. Date : `created_at`.

## Format de retour

Voir `~/.local/share/agentkit/agents/researcher.md`.
