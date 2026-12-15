# Brief researcher : GitHub

Sources : dépôts, issues, code. Outil : `gh` (testé le 2026-12-05 : `gh search repos|issues|code` rendent du JSON).
`gh` non connecté ou refusé : une ligne `Source github : <raison>`, puis WebSearch `site:github.com`.

## Budget

6 recherches, 5 dépôts dont tu lis le README, 5 issues ou discussions lues.

## Commandes

```bash
gh search repos "<mots>" --sort stars --limit 8 --json fullName,description,stargazersCount,pushedAt,license,url
gh search issues "<mots>" --limit 8 --json title,url,state,createdAt,commentsCount
gh search code "<motif>" --limit 8 --json repository,path,url
gh api repos/<owner>/<repo>/readme --jq .content | base64 -d      # README
gh api repos/<owner>/<repo>/issues/<n> --jq '.title,.body'         # une issue
```

- Juger un dépôt vivant : `pushedAt` de moins de 12 mois, issues qui reçoivent des réponses,
  licence lue. Un dépôt abandonné se dit.
- Étoiles = adoption, pas qualité : le dire quand c'est la seule preuve.
- `gh search code` demande d'être connecté ; sinon `Source github code : non connecté`.

## Fait attendu

URL lue : celle du README, de l'issue ou du fichier réellement ouvert. Extrait : phrase du README ou
de l'issue. Date : `pushedAt` du dépôt, ou date de l'issue.

## Format de retour

Voir `~/.local/share/agentkit/agents/researcher.md`.
