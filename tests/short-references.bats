#!/usr/bin/env bats
# No short reference (without "agentkit:") to the plugin's skills, agents and workflows, in the contexts
# `name`, Agent(name), subagent_type, agentType, "target", workflow('name'), /name, [[name]].
# Accepted limit: prose without backticks ("the qa agent") cannot be detected; the plugin's convention is
# to always quote a name between backticks and prefixed. This is the condition for activating the plugin on a machine.

REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
PLUGIN="$REPO_ROOT/claude"

# short_references <plugin root>: one "file:line: [context] text" line per short reference.
short_references() {
  python3 -I -c "$(cat <<'PY'
import json, os, re, sys
from pathlib import Path

root = Path(sys.argv[1])
ALLOWLIST = {"orchestration", "Explore", "Plan", "general-purpose"}   # external skill, native agents
# Third-party content where a skill name may appear as a type/property: only code contexts count.
NO_NAMES = ("skills/video/", "skills/interface/schemas/", "skills/interface/sources/design-md/",
             "skills/interface/sources/ui-ux-pro-max/", "skills/interface/sources/design-taste/")
IGNORED = {"node_modules", "__pycache__", ".git", "fonts"}

skills = {p.name for p in (root / "skills").iterdir() if p.is_dir()} if (root / "skills").is_dir() else set()
agents = {p.name.split(".")[0] for p in (root / "agents").iterdir()} if (root / "agents").is_dir() else set()
flows = {p.stem for p in (root / "workflows").glob("*.js")}
skills, agents, flows = (s - ALLOWLIST for s in (skills, agents, flows))

def alt(names):
    return "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) or "(?!)"

every, sk, ag, wf = alt(skills | agents | flows), alt(skills), alt(agents), alt(flows)
CODE = {  # contexts valid in any text file
    "Agent(name)": re.compile(r"\bAgent\((" + ag + r")\)"),
    "subagent_type/agentType": re.compile(r"""(?:subagent_type|agentType)["']?\s*[:=]\s*["']?(""" + ag + r")(?![\w:-])"),
    "workflow('name')": re.compile(r"""\bworkflow\(\s*["'](""" + wf + r")[\"']"),
}
TARGET = re.compile(r'"target"\s*:\s*"(' + every + r')"')
PROSE = {  # prose contexts (md and json), outside code blocks
    "`name`": re.compile(r"(?<![\w`])(?<!guide )(?<!Adapted from )`(" + every + r")`(?![\w`]|\]\()"),
    "/name": re.compile(r"(?<![\w/.~:$@\\-])/(" + sk + r")(?![\w/:@-]|\.\w)"),
    "[[name]]": re.compile(r"\[\[(" + every + r")\]\]"),
}
FENCE = re.compile(r"^\s*(```|~~~)")

found = []
for folder, names, files in os.walk(root):
    names[:] = [n for n in names if n not in IGNORED]
    for f in files:
        p = Path(folder) / f
        rel = p.relative_to(root).as_posix()
        ext = p.suffix.lstrip(".")
        if ext not in ("md", "json", "js", "mjs", "py", "tmpl", "sh"):
            continue
        try:
            lines = p.read_text(encoding="utf-8").split("\n")
        except (OSError, UnicodeDecodeError):
            continue
        prose = ext in ("md", "json", "tmpl") and not rel.startswith(NO_NAMES)
        block = False
        for i, l in enumerate(lines, 1):
            if ext in ("md", "tmpl") and FENCE.match(l):
                block = not block
                continue
            rules = dict(CODE)
            if ext == "json":
                rules["\"target\""] = TARGET
            if prose and not block:
                rules.update(PROSE)
            for ctx, pattern in rules.items():
                for m in pattern.finditer(l):
                    if ctx == "/name" and l[m.start() - 1:m.start()] == "`" and l[:m.start()].count("`") % 2 == 0:
                        continue
                    found.append(f"{rel}:{i}: [{ctx}] {m.group(1)}")
print("\n".join(found))
PY
)" "$1"
}

fixture() {
  F="$BATS_TEST_TMPDIR/plugin"
  mkdir -p "$F/skills/alpha" "$F/skills/video/cli" "$F/agents" "$F/workflows" "$F/rules"
  echo '---' > "$F/agents/beta.md"
  echo "export const meta = { name: 'gamma' }" > "$F/workflows/gamma.js"
}

@test "plugin: no short reference to a skill, an agent or a workflow" {
  run short_references "$PLUGIN"
  [ "$status" -eq 0 ]
  [ -z "$output" ] || { echo "$output"; false; }
}

@test "detects every short reference context (fixture)" {
  fixture
  printf '%s\n' 'see `alpha`.' 'then `/alpha x` and [[beta]].' 'Agent(beta) ; subagent_type: beta' > "$F/rules/a.md"
  printf '%s\n' "agent('x', { agentType: 'beta' }); workflow('gamma', {})" > "$F/workflows/gamma.js"
  printf '%s\n' '[{"target": "alpha"}]' > "$F/routes.json"
  run short_references "$F"
  [ "$status" -eq 0 ]
  for expected in 'rules/a.md:1: [`name`] alpha' 'rules/a.md:2: [/name] alpha' 'rules/a.md:2: [[[name]]] beta' \
      'rules/a.md:3: [Agent(name)] beta' 'rules/a.md:3: [subagent_type/agentType] beta' \
      "workflows/gamma.js:1: [subagent_type/agentType] beta" "workflows/gamma.js:1: [workflow('name')] gamma" \
      'routes.json:1: ["target"] alpha'; do
    case "$output" in *"$expected"*) ;; *) echo "not detected: $expected"; echo "$output"; false ;; esac
  done
}

@test "lets through: prefixed names, allowlist, code block, guide, link, path, word, third-party content" {
  fixture
  printf '%s\n' 'see `agentkit:alpha` and `/agentkit:alpha`, [[agentkit:beta]], [[note-slug]], Agent(agentkit:beta), Agent(Explore), Agent(general-purpose).' \
    'external skill `orchestration`, native agents `Plan`.' \
    'guide `alpha`, Adapted from `alpha` (other), [`alpha`](../alpha/SKILL.md), `grep`/alpha, word alpha, ~/.claude/skills/alpha/x.md, https://x.io/alpha.' \
    '```bash' 'ls `alpha` /alpha' '```' 'subagent_type: agentkit:beta' > "$F/rules/a.md"
  printf '%s\n' 'The `alpha` type of the component.' > "$F/skills/video/cli/ref.md"
  run short_references "$F"
  [ "$status" -eq 0 ]
  [ -z "$output" ] || { echo "$output"; false; }
}

@test "a short name in a code block is tolerated, but not subagent_type" {
  fixture
  printf '%s\n' '```text' 'subagent_type: beta' '```' > "$F/rules/a.md"
  run short_references "$F"
  [[ "$output" == *"rules/a.md:2: [subagent_type/agentType] beta"* ]] || { echo "$output"; false; }
}
