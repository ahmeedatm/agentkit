#!/usr/bin/env bash
# Parité entre l'ancien plugin (~/.claude/plugins-local/asif, ou le dossier donné) et claude/ : mêmes skills, agents,
# hooks, règles et workflows, aux éléments près partis dans asif-perso (perso) et tafat (visuel : 3 skills, 4 agents
# impeccable, règle front-design, garde de schémas, style de sortie).
# Usage : tests/parite-avant-apres.sh [ancien-plugin]
set -u
ICI="$(cd "$(dirname "$0")/.." && pwd)"
ANCIEN="${1:-$HOME/.claude/plugins-local/asif}"
[ -d "$ANCIEN" ] || { echo "ancien plugin introuvable : $ANCIEN" >&2; exit 2; }
exec python3 - "$ANCIEN" "$ICI/claude" <<'PY'
import json, sys
from pathlib import Path
ancien, nouveau = Path(sys.argv[1]), Path(sys.argv[2])
PERSO = {"skills": {"meilleur-prix", "trier-etoiles"}, "agents": {"coach", "voyage-planner"}}
PERSO_HOOKS = ("index_vault.py", "guard-vault-longueur.py", "guard-schema-mots.py")
TAFAT = {"skills": {"interface", "video", "technical-drawing"}, "rules": {"front-design.md"}}
echecs = []
def noms(p, motif):
    return {x.name for x in p.glob(motif)}
sk_a = {x.name for x in (ancien / "skills").iterdir() if (x / "SKILL.md").is_file()} - PERSO["skills"] - TAFAT["skills"]
sk_n = {x.name for x in (nouveau / "skills").iterdir() if (x / "SKILL.md").is_file()}
ag_a = {x.name.split(".")[0] for x in (ancien / "agents").iterdir() if not x.name.startswith("impeccable-")} - PERSO["agents"]
ag_n = {x.name.split(".")[0] for x in (nouveau / "agents").iterdir()}
ru_a = {x.name for x in (ancien / "rules" / "commun").glob("*.md")} - TAFAT["rules"]
ru_n = {x.name for x in (nouveau / "rules" / "commun").glob("*.md")}
wf_a = {x.stem.replace("private_", "") for x in (ancien / "workflows").glob("*.js")}
wf_n = {x.stem for x in (nouveau / "workflows").glob("*.js")}
def cmds(p):
    d = json.load(open(p / "hooks" / "hooks.json")); d = d.get("hooks", d)
    return sorted(h["command"] for gs in d.values() for g in gs for h in g["hooks"])
ho_a = [c for c in cmds(ancien) if not any(x in c for x in PERSO_HOOKS)]
ho_n = [c for c in cmds(nouveau) if "installer-lance" not in c]
for nom, a, b in (("skills", sk_a, sk_n), ("agents", ag_a, ag_n), ("règles", ru_a, ru_n), ("workflows", wf_a, wf_n)):
    if a != b:
        echecs.append("%s : manque %s ; en trop %s" % (nom, sorted(a - b), sorted(b - a)))
if ho_a != ho_n:
    echecs.append("hooks : %d avant (hors perso), %d après" % (len(ho_a), len(ho_n)))
if (nouveau / "output-styles").exists():
    echecs.append("un style de sortie reste dans asif (il est dans tafat)")
if echecs:
    print("\n".join(echecs)); sys.exit(1)
print("OK parité : skills=%d agents=%d hooks=%d règles=%d workflows=%d style=0" % (len(sk_n), len(ag_n), len(ho_n), len(ru_n), len(wf_n)))
PY
