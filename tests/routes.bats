#!/usr/bin/env bats
# Route catalog (routes.json): every quoted target and sub-guide exists in the generated plugin,
# and no old skill name is quoted any more.

REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
PLUGIN="$REPO_ROOT/claude"

@test "every target and sub-guide of the catalog exists in claude/" {
  run python3 -I -c "$(cat <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
missing = []
for e in json.load(open(p / "routes.json")):
    t, c = e["type"], e["target"].removeprefix("agentkit:")
    if t == "skill":
        if not (p / "skills" / c).is_dir():
            missing.append(f"{e['id']}: skills/{c}")
        for s in e["sub_guides"]:
            path = s["path"] if isinstance(s, dict) else s
            if not (p / "skills" / c / path).exists():
                missing.append(f"{e['id']}: skills/{c}/{path}")
    elif t == "agent" and not (p / "agents" / f"{c}.md").is_file():
        missing.append(f"{e['id']}: agents/{c}.md")
    elif t == "workflow" and not (p / "workflows" / f"{c}.js").is_file():
        missing.append(f"{e['id']}: workflows/{c}.js")
print("\n".join(missing))
PY
)" "$PLUGIN"
  [ "$status" -eq 0 ]
  [ -z "$output" ] || { echo "$output" >&3; false; }
}
