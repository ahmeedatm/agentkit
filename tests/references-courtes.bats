#!/usr/bin/env bats
# Aucune référence courte (sans « agentkit: ») aux skills, agents et workflows du plugin, dans les contextes
# `nom`, Agent(nom), subagent_type, agentType, "cible", workflow('nom'), /nom, [[nom]].
# Limite assumée : la prose sans backticks (« l'agent qa ») n'est pas détectable ; la convention du plugin est
# de citer un nom toujours entre backticks et préfixé. C'est la condition d'activation du plugin sur une machine.

REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
PLUGIN="$REPO_ROOT/claude"

# references_courtes <racine du plugin> : une ligne « fichier:ligne: [contexte] texte » par référence courte.
references_courtes() {
  python3 -I -c "$(cat <<'PY'
import json, os, re, sys
from pathlib import Path

racine = Path(sys.argv[1])
LISTE_BLANCHE = {"orchestration", "Explore", "Plan", "general-purpose"}   # skill externe, agents natifs
# Contenu d'un tiers où « `security` » est un type de composant et « /go » une page : seuls les contextes de code comptent.
SANS_NOMS = ("skills/video/", "skills/interface/schemas/", "skills/interface/sources/design-md/",
             "skills/interface/sources/ui-ux-pro-max/", "skills/interface/sources/design-taste/",
             "skills/security-audit/ATTACK-CLASSES.md")
IGNORES = {"node_modules", "__pycache__", ".git", "fonts"}

skills = {p.name for p in (racine / "skills").iterdir() if p.is_dir()} if (racine / "skills").is_dir() else set()
agents = {p.name.split(".")[0] for p in (racine / "agents").iterdir()} if (racine / "agents").is_dir() else set()
flux = {p.stem for p in (racine / "workflows").glob("*.js")}
skills, agents, flux = (s - LISTE_BLANCHE for s in (skills, agents, flux))

def alt(noms):
    return "|".join(re.escape(n) for n in sorted(noms, key=len, reverse=True)) or "(?!)"

tous, sk, ag, wf = alt(skills | agents | flux), alt(skills), alt(agents), alt(flux)
CODE = {  # contextes valables dans tout fichier texte
    "Agent(nom)": re.compile(r"\bAgent\((" + ag + r")\)"),
    "subagent_type/agentType": re.compile(r"""(?:subagent_type|agentType)["']?\s*[:=]\s*["']?(""" + ag + r")(?![\w:-])"),
    "workflow('nom')": re.compile(r"""\bworkflow\(\s*["'](""" + wf + r")[\"']"),
}
CIBLE = re.compile(r'"cible"\s*:\s*"(' + tous + r')"')
PROSE = {  # contextes de prose (md et json), hors blocs de code
    "`nom`": re.compile(r"(?<![\w`])(?<!guide )(?<!Adapté de )`(" + tous + r")`(?![\w`]|\]\()"),
    "/nom": re.compile(r"(?<![\w/.~:$@\\-])/(" + sk + r")(?![\w/:@-]|\.\w)"),
    "[[nom]]": re.compile(r"\[\[(" + tous + r")\]\]"),
}
FENCE = re.compile(r"^\s*(```|~~~)")

trouves = []
for dossier, noms, fichiers in os.walk(racine):
    noms[:] = [n for n in noms if n not in IGNORES]
    for f in fichiers:
        p = Path(dossier) / f
        rel = p.relative_to(racine).as_posix()
        ext = p.suffix.lstrip(".")
        if ext not in ("md", "json", "js", "mjs", "py", "tmpl", "sh"):
            continue
        try:
            lignes = p.read_text(encoding="utf-8").split("\n")
        except (OSError, UnicodeDecodeError):
            continue
        prose = ext in ("md", "json", "tmpl") and not rel.startswith(SANS_NOMS)
        bloc = False
        for i, l in enumerate(lignes, 1):
            if ext in ("md", "tmpl") and FENCE.match(l):
                bloc = not bloc
                continue
            regles = dict(CODE)
            if ext == "json":
                regles["\"cible\""] = CIBLE
            if prose and not bloc:
                regles.update(PROSE)
            for ctx, motif in regles.items():
                for m in motif.finditer(l):
                    if ctx == "/nom" and l[m.start() - 1:m.start()] == "`" and l[:m.start()].count("`") % 2 == 0:
                        continue
                    trouves.append(f"{rel}:{i}: [{ctx}] {m.group(1)}")
print("\n".join(trouves))
PY
)" "$1"
}

fixture() {
  F="$BATS_TEST_TMPDIR/plugin"
  mkdir -p "$F/skills/alpha" "$F/skills/video/cli" "$F/agents" "$F/workflows" "$F/rules"
  echo '---' > "$F/agents/beta.md"
  echo "export const meta = { name: 'gamma' }" > "$F/workflows/gamma.js"
}

@test "plugin : aucune référence courte à un skill, un agent ou un workflow" {
  run references_courtes "$PLUGIN"
  [ "$status" -eq 0 ]
  [ -z "$output" ] || { echo "$output"; false; }
}

@test "détecte chaque contexte de référence courte (fixture)" {
  fixture
  printf '%s\n' 'voir `alpha`.' 'puis `/alpha x` et [[beta]].' 'Agent(beta) ; subagent_type: beta' > "$F/rules/a.md"
  printf '%s\n' "agent('x', { agentType: 'beta' }); workflow('gamma', {})" > "$F/workflows/gamma.js"
  printf '%s\n' '[{"cible": "alpha"}]' > "$F/portes.json"
  run references_courtes "$F"
  [ "$status" -eq 0 ]
  for attendu in 'rules/a.md:1: [`nom`] alpha' 'rules/a.md:2: [/nom] alpha' 'rules/a.md:2: [[[nom]]] beta' \
      'rules/a.md:3: [Agent(nom)] beta' 'rules/a.md:3: [subagent_type/agentType] beta' \
      "workflows/gamma.js:1: [subagent_type/agentType] beta" "workflows/gamma.js:1: [workflow('nom')] gamma" \
      'portes.json:1: ["cible"] alpha'; do
    case "$output" in *"$attendu"*) ;; *) echo "non détecté : $attendu"; echo "$output"; false ;; esac
  done
}

@test "laisse passer : noms préfixés, liste blanche, bloc de code, guide, lien, chemin, mot, contenu d'un tiers" {
  fixture
  printf '%s\n' 'voir `agentkit:alpha` et `/agentkit:alpha`, [[agentkit:beta]], [[slug-du-vault]], Agent(agentkit:beta), Agent(Explore), Agent(general-purpose).' \
    'skill externe `orchestration`, agents natifs `Plan`.' \
    'guide `alpha`, Adapté de `alpha` (autre), [`alpha`](../alpha/SKILL.md), `grep`/alpha, mot alpha, ~/.claude/skills/alpha/x.md, https://x.io/alpha.' \
    '```bash' 'ls `alpha` /alpha' '```' 'subagent_type: agentkit:beta' > "$F/rules/a.md"
  printf '%s\n' 'Le type `alpha` du composant.' > "$F/skills/video/cli/ref.md"
  run references_courtes "$F"
  [ "$status" -eq 0 ]
  [ -z "$output" ] || { echo "$output"; false; }
}

@test "un nom court dans un bloc de code est toléré, mais pas subagent_type" {
  fixture
  printf '%s\n' '```text' 'subagent_type: beta' '```' > "$F/rules/a.md"
  run references_courtes "$F"
  [[ "$output" == *"rules/a.md:2: [subagent_type/agentType] beta"* ]] || { echo "$output"; false; }
}
