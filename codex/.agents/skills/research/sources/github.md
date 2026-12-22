# Researcher brief: GitHub

Sources: repositories, issues, code. Tool: `gh` (tested on 2026-12-05: `gh search repos|issues|code` return JSON).
`gh` not logged in or refused: one line `Source github : <reason>`, then WebSearch `site:github.com`.

## Budget

6 searches, 5 repositories whose README you read, 5 issues or discussions read.

## Commands

```bash
gh search repos "<words>" --sort stars --limit 8 --json fullName,description,stargazersCount,pushedAt,license,url
gh search issues "<words>" --limit 8 --json title,url,state,createdAt,commentsCount
gh search code "<pattern>" --limit 8 --json repository,path,url
gh api repos/<owner>/<repo>/readme --jq .content | base64 -d      # README
gh api repos/<owner>/<repo>/issues/<n> --jq '.title,.body'         # one issue
```

- Judging a repository alive: `pushedAt` less than 12 months ago, issues that get answers,
  license read. An abandoned repository is stated.
- Stars = adoption, not quality: say so when it is the only evidence.
- `gh search code` requires being logged in; otherwise `Source github code : not logged in`.

## Expected fact

URL read: that of the README, issue or file actually opened. Excerpt: sentence from the README or
the issue. Date: the repository's `pushedAt`, or the issue's date.

## Return format

See `~/.local/share/agentkit/agents/researcher.md`.
