# Jalon 0 (essai jetable du 2026-12-13)

| Point | Verdict | Conséquence |
|---|---|---|
| rulesync 46 produit un plugin Claude complet | partiel : cible `claudecode-plugin` écrit `agents/`, `skills/`, `hooks/hooks.json`, `workflows/`, `.mcp.json`. Pas de `plugin.json`, de style de sortie ni de règles. Il perd `tools:` et `color:` des agents (lecture seule d'un agent perdue) et refuse deux agents au YAML non cité. | `claude/` = copie fidèle faite par `tools/generer.py` ; rulesync sert agy, OpenCode, Codex |
| `${CLAUDE_PLUGIN_ROOT}` développé | agents : oui (vérifié, `claude -p`) ; skills, hooks : oui (doc) ; workflows : NON (l'agent d'un workflow reçoit le texte brut) | workflows et appelants hors Claude : `~/.local/share/agentkit` ; règles : `contexte.py` remplace la variable |
| mise à jour auto d'une marketplace | clé `autoUpdate` sur l'entrée `extraKnownMarketplaces` (doc Claude Code, défaut désactivée). Non vérifiée en vrai. | `dotfiles` lance aussi `claude plugin marketplace update agentkit` à chaque passage (repli) |
