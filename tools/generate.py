#!/usr/bin/env python3
"""Generates the repository's committed outputs from `.rulesync/`: claude/ (full plugin), grok/ (Grok plugin), agy/, opencode/, codex/.

  python3 tools/generate.py            writes claude/ grok/ agy/ opencode/ codex/ and generation-report.md
  python3 tools/generate.py --check    touches nothing; exit 1 if an output differs from the generation

claude/  : copy of `extras/claude/` (skills, workflows, rules, scripts); `agents/*.md` and `hooks/hooks.json`
           are generated from `adapters/claude.json`, `models.json` and `hooks-manifest.json`. rulesync 46 loses
           `tools:` and `color:` of Claude agents, so it is not trusted with this plugin (milestone 0, planned fallback).
grok/    : same tree as claude/ (`.claude-plugin/` format, read by Grok) without workflows or output styles; `agents/*.md` and
           `hooks/hooks.json` come from `adapters/grok.json` (`todo_write` matcher, ${GROK_PLUGIN_ROOT}). Not rulesync:
           its `grokbuild` target (alias `grokcli`, rulesync 46) writes `.grok/skills`, `.grok/agents` and AGENTS.md, with no
           plugin, none of our hooks and no timeouts. Output is "untried": never run with `grok`.
others   : rulesync (antigravity-plugin, opencode, codexcli) on an input tree where ${CLAUDE_PLUGIN_ROOT} is
           the stable path ~/.local/share/agentkit. A feature a CLI lacks is skipped and listed in
           generation-report.md. Python 3.9+, standard library only + rulesync.
"""
import filecmp
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / ".rulesync"
EXTRAS = SRC / "extras" / "claude"
STABLE = "~/.local/share/agentkit"
OUTPUTS = ("claude", "grok", "agy", "opencode", "codex")
TARGETS = {"agy": ("antigravity-plugin", "rules,subagents,skills"),
          "opencode": ("opencode", "rules,subagents,skills"),
          "codex": ("codexcli", "rules,subagents,skills")}


def plugin_name() -> str:
    """Plugin name read from its manifest: the folder name changes from one worktree to another."""
    return json.loads((EXTRAS / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["name"]


def copy_tree(src, dst):
    """Copies a tree keeping the executable bits; ignores the caches of Python and pytest."""
    for p in sorted(Path(src).rglob("*")):
        rel = p.relative_to(src)
        if {"__pycache__", ".pytest_cache"} & set(rel.parts) or p.suffix == ".pyc" or p.name == ".DS_Store":
            continue
        target = Path(dst) / rel
        if p.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)


# Guards and context hooks: too short a timeout makes them silently skip (fail open), hence at least 10 s.
MIN_TIMEOUT = 10
SAFEGUARDS = {("guard-bash.py", ""), ("guard-delete.py", ""), ("guard-test-weaken.py", ""), ("require-tasks.py", ""),
              ("stop-tasks.py", ""), ("guard-unbounded-wait.py", ""), ("jev", "branch"),
              ("context.py", None), ("compaction-snapshot.sh", "")}   # args None = whatever the arguments


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_adapters(folder=None):
    """{name: adapter} read from `.rulesync/adapters/*.json`."""
    folder = Path(folder) if folder else SRC / "adapters"
    return {a["name"]: a for a in (load_json(f) for f in sorted(folder.glob("*.json")))}


def validate_manifest(manifest):
    """Rejects a hook entry without an explicit timeout, or a guard under MIN_TIMEOUT seconds."""
    for group in manifest["groups"]:
        for h in group["hooks"]:
            name = os.path.basename(h["script"])
            timeout = h.get("timeout")
            if not isinstance(timeout, int) or isinstance(timeout, bool) or timeout <= 0:
                raise SystemExit("hook without an explicit timeout: %s %s" % (h["script"], h.get("args", "")))
            args = h.get("args", "")
            if timeout < MIN_TIMEOUT and ((name, args) in SAFEGUARDS or (name, None) in SAFEGUARDS):
                raise SystemExit("guard under %d s: %s %s (%d s)" % (MIN_TIMEOUT, h["script"], args, timeout))


def _family_tools(adapter, group):
    except_tools = set(group.get("except_tools", []))
    tools = []
    for fam in group["family"]:
        for name in adapter["tools"].get(fam, []):
            if name not in except_tools and name not in tools:
                tools.append(name)
    return tools


def _matcher(group, adapter):
    if group.get("all_tools"):
        return "*"
    if "matcher" in group:
        return group["matcher"]
    if "family" not in group:
        return None
    # The marketplace publishes this output, and Grok loads it as is.
    # Without the grok adapter's tool names, run_terminal_command,
    # search_replace and spawn_subagent never fire the hook.
    sources = [adapter]
    if adapter.get("name") == "claude":
        grok = load_adapters().get("grok")
        if grok:
            sources.append(grok)
    tools = []
    for source in sources:
        for name in _family_tools(source, group):
            if name not in tools:
                tools.append(name)
    return "|".join(tools) if tools else None


def build_hooks_json(manifest, adapter):
    """hooks/hooks.json of the `adapter` host: groups in manifest order, hooks filtered by `hosts`."""
    validate_manifest(manifest)
    root = adapter["dirs"]["plugin_root"]
    hooks = {}
    for group in manifest["groups"]:
        event = adapter["events"].get(group["event"])
        entries = []
        for h in group["hooks"]:
            if adapter["name"] not in h["hosts"]:
                continue
            path = '"%s/%s"' % (root, h["script"])
            cmd = " ".join(x for x in (h.get("interpreter"), path, h.get("args")) if x)
            entries.append({"type": "command", "command": cmd, "timeout": h["timeout"]})
        if not entries or event is None:
            continue
        g = {}
        m = _matcher(group, adapter)
        if m is not None:
            g["matcher"] = m
        g["hooks"] = entries
        hooks.setdefault(event, []).append(g)
    output = {"hooks": hooks}
    if adapter.get("hook_modules"):   # interface modules (.tsx panel): specific to the host that loads them
        output["modules"] = manifest.get("modules", [])
    return json.dumps(output, ensure_ascii=False, indent=2) + "\n"


def _header(text):
    """(header lines without the `---`, body); empty header if the text has no front matter."""
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    return (m.group(1).split("\n"), text[m.end():]) if m else ([], text)


def render_agent(text, adapter, models):
    """Neutral agent (`tier`, `access`, `color`) -> host agent; adapter None: agent without any tool-specific field.
    Each field stays in place; a field the host does not carry (null in `agents`) is removed."""
    lines, body = _header(text)
    if not lines:
        return text
    cfg = (adapter or {}).get("agents") or {}
    out = []
    for l in lines:
        key, _, val = l.partition(":")
        val = val.strip()
        if key == "tier":
            col = (models["columns"].get(adapter["model_column"]) if adapter else None) or {}
            if models and val not in models["tiers"]:
                raise SystemExit("unknown tier: %s" % val)
            if cfg.get("model") and col.get(val):
                out.append("%s: %s" % (cfg["model"], col[val]))
        elif key == "color":
            if cfg.get("color"):
                out.append("%s: %s" % (cfg["color"], val))
        elif key == "access":
            if cfg.get("tools"):
                tools = []
                for cap in (c.strip() for c in val.strip("[]").split(",") if c.strip()):
                    if cap not in cfg["access"]:
                        raise SystemExit("unknown capability for %s: %s" % (adapter["name"], cap))
                    tools += cfg["access"][cap]
                out.append("%s: %s" % (cfg["tools"], cfg.get("tools_sep", ", ").join(tools)))
        else:
            out.append(l)
    return "---\n" + "\n".join(out) + "\n---\n" + body


def write_agents(src, dst, adapter, models):
    dst.mkdir(parents=True, exist_ok=True)
    for f in sorted(Path(src).glob("*.md")):
        (dst / f.name).write_text(render_agent(f.read_text(encoding="utf-8"), adapter, models), encoding="utf-8")


def build_claude(dest):
    dest.mkdir(parents=True)
    adapters, models = load_adapters(), load_json(SRC / "models.json")
    manifest = load_json(SRC / "hooks-manifest.json")
    if (SRC / "skills").is_dir():
        copy_tree(SRC / "skills", dest / "skills")
    if (SRC / "workflows").is_dir():
        copy_tree(SRC / "workflows", dest / "workflows")
    copy_tree(EXTRAS, dest)
    write_agents(SRC / "subagents", dest / "agents", adapters["claude"], models)
    (dest / "hooks").mkdir(exist_ok=True)
    (dest / "hooks" / "hooks.json").write_text(build_hooks_json(manifest, adapters["claude"]), encoding="utf-8")
    copy_tree(SRC / "adapters", dest / "adapters")
    shutil.copy2(SRC / "models.json", dest / "models.json")
    manifest = dest / ".claude-plugin" / "plugin.json"
    if not manifest.is_file():
        raise SystemExit("extras/claude/.claude-plugin/plugin.json is missing")


def build_grok(dest):
    """grok/: plugin in the `.claude-plugin/` format (Grok reads it), without what Grok does not carry (workflows, output styles)."""
    dest.mkdir(parents=True)
    adapters, models = load_adapters(), load_json(SRC / "models.json")
    manifest = load_json(SRC / "hooks-manifest.json")
    if (SRC / "skills").is_dir():
        copy_tree(SRC / "skills", dest / "skills")
    copy_tree(EXTRAS, dest)
    shutil.rmtree(dest / "pi", ignore_errors=True)   # pi harness package: shipped by the claude/ plugin
    shutil.rmtree(dest / "output-styles", ignore_errors=True)   # not read by Grok: the installer writes the active style as a rule
    write_agents(SRC / "subagents", dest / "agents", adapters["grok"], models)
    (dest / "hooks").mkdir(exist_ok=True)
    (dest / "hooks" / "hooks.json").write_text(build_hooks_json(manifest, adapters["grok"]), encoding="utf-8")
    copy_tree(SRC / "adapters", dest / "adapters")
    shutil.copy2(SRC / "models.json", dest / "models.json")


def stable_text(path):
    if path.suffix in (".md", ".json", ".js", ".mjs", ".py", ".sh", ".txt", ".yaml", ".yml", ".toml", ".ts"):
        try:
            t = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return
        if "${CLAUDE_PLUGIN_ROOT}" in t:
            path.write_text(t.replace("${CLAUDE_PLUGIN_ROOT}", STABLE), encoding="utf-8")


def plugin_header(text):
    """(header, body): the plugin front matter (`on-demand:`, `if-path:`, read by hooks/context.py) is removed,
    rulesync adds its own. The other CLIs get the whole rule: they have no on-demand loading."""
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    return (m.group(1), text[m.end():]) if m else ("", text)


def input_tree(tmp):
    """rulesync input: skills, subagents and rules, without the Claude Code specific variable."""
    ent = tmp / ".rulesync"
    copy_tree(SRC / "skills", ent / "skills")
    write_agents(SRC / "subagents", ent / "subagents", None, None)
    rules = ent / "rules"
    rules.mkdir(parents=True)
    (rules / "00-agentkit.md").write_text(
        '---\nroot: true\ntargets: ["*"]\ndescription: "agentkit common rules"\nglobs: ["**/*"]\n---\n'
        "# %s\n\nRules of this plugin: see the files in this folder.\n" % plugin_name(), encoding="utf-8")
    for r in sorted(f for d in ("common", "personal") for f in (EXTRAS / "rules" / d).glob("*.md")):
        header, body = plugin_header(r.read_text(encoding="utf-8"))
        if "if-path" in header:   # machine-specific rule: a static rule cannot make it conditional
            continue
        desc = "agentkit rule: " + r.stem
        (rules / r.name).write_text(
            '---\nroot: false\ntargets: ["*"]\ndescription: "%s"\nglobs: ["**/*"]\n---\n%s' % (desc, body), encoding="utf-8")
    for p in ent.rglob("*"):
        if p.is_file():
            stable_text(p)
    return tmp


def build_others(dest, report):
    with tempfile.TemporaryDirectory() as t:
        tmp = input_tree(Path(t))
        for name, (target, functions) in TARGETS.items():
            output = dest / name
            output.mkdir(parents=True)
            r = subprocess.run(["rulesync", "generate", "--targets", target, "--features", functions,
                                "--output-roots", str(output), "--silent"], cwd=str(tmp), capture_output=True, text=True)
            if r.returncode != 0:
                raise SystemExit("rulesync %s failed: %s" % (target, (r.stderr or r.stdout)[-400:]))
            n = sum(1 for p in output.rglob("*") if p.is_file())
            report.append((name, n))


def count_items(path, pattern):
    return len(list(Path(path).glob(pattern)))


def write_report(dest, tallies):
    wf = count_items(SRC / "workflows", "*.js") if (SRC / "workflows").is_dir() else 0
    hooks = count_items(EXTRAS / "hooks", "*.py") + count_items(EXTRAS / "hooks", "*.sh")
    lines = ["# Generation report", "",
              "Generated by `tools/generate.py`: do not edit. A feature a CLI lacks is skipped, never blocking.", "",
              "| Feature | CLI | Status | Reason |", "|---|---|---|---|"]
    for cli in ("agy", "opencode", "codex"):
        lines.append("| %d workflows | %s | skipped | workflows are specific to Claude Code |" % (wf, cli))
        lines.append("| %d hook scripts | %s | skipped | installed by `bin/installer.py` through `agentkit-hook-bridge` |" % (hooks, cli))
        lines.append("| nested skills (subfolder `SKILL.md`) | %s | skipped | rulesync only reads `skills/<name>/SKILL.md` |" % cli)
    lines += ["| agent `tier`, `access` and `color` | codex | removed | neutral fields, no equivalent |",
               "| %d workflows | grok | skipped | workflows are specific to Claude Code |" % wf,
               "| `grok/` plugin (skills, agents, hooks, rules) | grok | untried | written from Grok's public code, never run with `grok` (lot F) |",
               "| Jev router, delegation guard, compaction hooks | grok | skipped | no established equivalent under Grok |"]
    for name, a in sorted(load_adapters().items()):
        lines += ["| %s | %s | gap | `%s` adapter |" % (e, name, name) for e in a.get("gaps", [])]
    lines += ["",
               "Generated files: " + ", ".join("%s %d" % (n, c) for n, c in tallies) + ".", ""]
    (dest / "generation-report.md").write_text("\n".join(lines), encoding="utf-8")


def build(dest):
    build_claude(dest / "claude")
    build_grok(dest / "grok")
    tallies = [("grok", sum(1 for p in (dest / "grok").rglob("*") if p.is_file()))]
    build_others(dest, tallies)
    write_report(dest, tallies)


def difference(a, b, path=""):
    """List of differences (content, presence, executable bit) between two trees."""
    gaps = []
    cmp = filecmp.dircmp(a, b)
    gaps += ["expected only: %s%s" % (path, n) for n in cmp.left_only]
    gaps += ["extra: %s%s" % (path, n) for n in cmp.right_only]
    for n in cmp.common_files:
        pa, pb = Path(a) / n, Path(b) / n
        if not filecmp.cmp(pa, pb, shallow=False):
            gaps.append("content: %s%s" % (path, n))
        elif (pa.stat().st_mode & 0o111) != (pb.stat().st_mode & 0o111):
            gaps.append("mode : %s%s" % (path, n))
    for n in cmp.common_dirs:
        gaps += difference(Path(a) / n, Path(b) / n, "%s%s/" % (path, n))
    return gaps


def main(argv):
    if not shutil.which("rulesync"):
        raise SystemExit("rulesync not found (brew install rulesync)")
    with tempfile.TemporaryDirectory() as t:
        dest = Path(t)
        build(dest)
        if "--check" in argv:
            gaps = []
            for name in OUTPUTS:
                if not (ROOT / name).is_dir():
                    gaps.append("missing output: %s/" % name)
                else:
                    gaps += difference(dest / name, ROOT / name, name + "/")
            if (ROOT / "generation-report.md").read_text(encoding="utf-8") != (dest / "generation-report.md").read_text(encoding="utf-8") if (ROOT / "generation-report.md").is_file() else True:
                gaps.append("content: generation-report.md")
            if gaps:
                print("\n".join(gaps[:40]))
                print("%d difference(s): rerun `python3 tools/generate.py`" % len(gaps), file=sys.stderr)
                return 1
            print("generation up to date")
            return 0
        for name in OUTPUTS:
            if (ROOT / name).exists():
                shutil.rmtree(ROOT / name)
            shutil.copytree(dest / name, ROOT / name, copy_function=shutil.copy2)
        shutil.copy2(dest / "generation-report.md", ROOT / "generation-report.md")
        print("generated: " + ", ".join(OUTPUTS))
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
