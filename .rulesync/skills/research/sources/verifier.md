# Verifier brief

A FRESH `agentkit:researcher` agent: it has seen neither the searches nor the reasoning of the synthesis. It receives
the report and the list of facts (fact, URL, excerpt, date).

## Task

1. Reopen the URL of every key claim (those the conclusion depends on), plus at most 5 others
   picked at random from the rest.
2. Look for the excerpt on the page (WebFetch, or `curl` for an API).
3. Return per fact:
   - `confirmed`: excerpt found as is;
   - `not found`: page opened but excerpt absent or different (copy what the page says);
   - `inaccessible`: page not opened (code or reason).
4. Spot the report's claims with no fact behind them: a "no source" list.
5. Two lists at the end: "sources cited" (all the URLs of the report) and "sources read"
   (those you actually opened).

## Return

```
- <fact> : confirmed | not found | inaccessible  (<one-line proof>)
No source: <claims of the report with no fact>
Sources cited: <urls>
Sources read: <urls>
```

No opinion on the report's quality, no correction: the session removes or sources.
