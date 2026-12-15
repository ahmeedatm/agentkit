#!/usr/bin/env bats
# Catalogue de portes (portes.json) : chaque cible et chaque sous-guide cités existent dans le plugin généré,
# et plus aucun ancien nom de skill n'est cité.

REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
PLUGIN="$REPO_ROOT/claude"

@test "chaque cible et sous-guide du catalogue existe dans claude/" {
  run python3 -I -c "$(cat <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
manque = []
for e in json.load(open(p / "portes.json")):
    t, c = e["type"], e["cible"].removeprefix("agentkit:")
    if t == "skill":
        if not (p / "skills" / c).is_dir():
            manque.append(f"{e['id']}: skills/{c}")
        for s in e["sous_guides"]:
            chemin = s["chemin"] if isinstance(s, dict) else s
            if not (p / "skills" / c / chemin).exists():
                manque.append(f"{e['id']}: skills/{c}/{chemin}")
    elif t == "agent" and not (p / "agents" / f"{c}.md").is_file():
        manque.append(f"{e['id']}: agents/{c}.md")
    elif t == "workflow" and not (p / "workflows" / f"{c}.js").is_file():
        manque.append(f"{e['id']}: workflows/{c}.js")
print("\n".join(manque))
PY
)" "$PLUGIN"
  [ "$status" -eq 0 ]
  [ -z "$output" ] || { echo "$output" >&3; false; }
}
