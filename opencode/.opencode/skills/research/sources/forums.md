# Researcher brief: forums

Sources: Hacker News (main), Reddit (often blocked).

## Budget

6 queries, 5 threads read, 10 comments quoted at most.

## Hacker News (Algolia, tested on 2026-12-05: HTTP 200)

```bash
curl -s 'https://hn.algolia.com/api/v1/search?query=<words>&tags=story&hitsPerPage=8'
curl -s 'https://hn.algolia.com/api/v1/search?query=<words>&tags=comment&hitsPerPage=8'
curl -s 'https://hn.algolia.com/api/v1/items/<objectID>'    # whole thread with comments
```

- Hits give `title`, `url`, `points`, `num_comments`, `objectID`, `created_at`.
- The URL to cite is `https://news.ycombinator.com/item?id=<objectID>`, opened through `items/<id>`.
- A comment is an opinion, not a proof: the fact says "a commenter states". Prefer
  threads with many points and comments, and say when the view is isolated.

## Reddit

Tested on 2026-12-05 from a Mac: `www.reddit.com/…/search.json` returns 403 (generic or browser
User-Agent), `old.reddit.com` returns an HTML "Welcome to Reddit" page and not JSON, `oauth.reddit.com`
403. Try ONE request:

```bash
curl -sL -A 'research-script/1.0' 'https://www.reddit.com/r/<sub>/search.json?q=<words>&restrict_sr=1&limit=8'
```

Refusal (403, 429, HTML instead of JSON): one line `Source reddit : refused (<code>)`, then a single
WebSearch `site:reddit.com <words>` and WebFetch of the threads found if the page opens. Do not insist.

## Expected fact

URL read: the thread or comment opened. Excerpt: sentence of the message, word for word. Date: `created_at`.

## Return format

See `~/.local/share/agentkit/agents/researcher.md`.
