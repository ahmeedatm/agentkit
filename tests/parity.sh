#!/usr/bin/env bash
# Parity between the old plugin (the given folder) and claude/: same skills, agents,
# hooks, rules and workflows, except the items moved to the private plugin (personal) or removed (taken out of the public plugin).
# Usage: tests/parity.sh <old-plugin>
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
OLD="${1:?usage: tests/parity.sh <folder of the old plugin>}"
[ -d "$OLD" ] || { echo "old plugin not found: $OLD" >&2; exit 2; }
exec python3 - "$OLD" "$HERE/claude" <<'PY'
import json, sys
from pathlib import Path
old, new = Path(sys.argv[1]), Path(sys.argv[2])
PERSONAL = {"skills": {"meilleur-prix", "trier-etoiles"}, "agents": {"coach", "voyage-planner"}}
PERSONAL_HOOKS = ("index_vault.py", "-longueur.py", "guard-schema-mots.py")
REMOVED = {"skills": {"interface", "video", "technical-drawing", "project", "product", "test", "skill-creator", "subagent-creator", "security-audit", "reverse-engineer-anything", "orca-cli"}, "rules": {"front-design.md"}}
failures = []
sk_a = {x.name for x in (old / "skills").iterdir() if (x / "SKILL.md").is_file()} - PERSONAL["skills"] - REMOVED["skills"]
sk_n = {x.name for x in (new / "skills").iterdir() if (x / "SKILL.md").is_file()}
ag_a = {x.name.split(".")[0] for x in (old / "agents").iterdir() if not x.name.startswith("impeccable-")} - PERSONAL["agents"]
ag_n = {x.name.split(".")[0] for x in (new / "agents").iterdir()}
ru_a = {x.name for x in (old / "rules" / "commun").glob("*.md")} - REMOVED["rules"]
ru_n = {x.name for x in (new / "rules" / "common").glob("*.md")}
wf_a = {x.stem.replace("private_", "") for x in (old / "workflows").glob("*.js")}
wf_n = {x.stem for x in (new / "workflows").glob("*.js")}
def cmds(p):
    d = json.load(open(p / "hooks" / "hooks.json")); d = d.get("hooks", d)
    return sorted(h["command"] for gs in d.values() for g in gs for h in g["hooks"])
ho_a = [c for c in cmds(old) if not any(x in c for x in PERSONAL_HOOKS)]
ho_n = [c for c in cmds(new) if "run-installer" not in c]
for name, a, b in (("skills", sk_a, sk_n), ("agents", ag_a, ag_n), ("rules", ru_a, ru_n), ("workflows", wf_a, wf_n)):
    if a != b:
        failures.append("%s: missing %s; extra %s" % (name, sorted(a - b), sorted(b - a)))
if ho_a != ho_n:
    failures.append("hooks: %d before (excluding personal), %d after" % (len(ho_a), len(ho_n)))
if failures:
    print("\n".join(failures)); sys.exit(1)
print("OK parity: skills=%d agents=%d hooks=%d rules=%d workflows=%d" % (len(sk_n), len(ag_n), len(ho_n), len(ru_n), len(wf_n)))
PY
