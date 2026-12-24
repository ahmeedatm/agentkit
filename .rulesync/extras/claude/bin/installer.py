#!/usr/bin/env python3
"""agentkit installer: adapts the user's Claude Code config (agentkit + work plugins) to agy and OpenCode.

Hybrid architecture:
1. Discovers the active plugins (`agentkit` + `atm` + `qa` + remaining rules of ~/.claude).
2. Builds a canonical `.rulesync/` source + fail-closed secret scan (`gitleaks` + regex).
3. Runs `rulesync generate` for each target CLI (`antigravity-plugin`, `opencodev1` / `opencode`).
4. Adds the optional private index and the universal hooks bridge (`agentkit-hook-bridge` + `agentkit-bridge.js`) and
   installs cleanly on the targets.

5. `grok` target (untried, written from Grok's public code): `common` rules (+ `personal` in the personal profile) and
   optional private index in ~/.grok/rules/, never a rule already present in the rules folder of ~/.claude; marked block of
   ~/.grok/config.toml (`[subagents.models]`; MCP servers only without ~/.claude.json or with --grok-mcp).
   The plugin itself (hooks) is installed with `grok plugin install <repo>#grok --trust`. Grok discards the output of
   SessionStart hooks: ~/.grok/rules/ is its only source of rules, hence the grok target by default as soon as Grok is installed.
6. `codex` target (bin/codex_target.py): rulesync `codexcli` output (marked block of ~/.codex/AGENTS.md, skills in
   ~/.agents/skills, agents in ~/.codex/agents) and the hooks bridge in ~/.codex/config.toml through `codex app-server`
   (hooks approved with the hash Codex computes, Orca's hooks.json untouched, `update_plan` turned on).

Usage: sync-config-cli [--dry-run] [--targets agy,opencode,grok,pi,codex] [--opencode-version auto|1|2]
                       [--plugins agentkit,atm,qa] [--no-hooks] [--grok-mcp]
"""
import argparse
import fcntl
import getpass
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parent   # sync_lib.py and agentkit-bridge.js live next to it (bin/ of the plugin)
sys.path.insert(0, str(LIB_DIR))

import sync_lib  # noqa: E402
import codex_target  # noqa: E402
from sync_lib import host, user_config  # noqa: E402   (adapters and private folder)

CLAUDE_DIR = Path.home() / ".claude"
STATE = Path("/var/lib/sync-config-cli") if os.geteuid() == 0 else Path.home() / ".local/state/sync-config-cli"
PLUGIN_AGY = "claude-agentkit"
# Old names installed by earlier versions: data used to clean them up, not compatibility aliases.
OLD_AGY_PLUGIN = "claude-asif"   # old name of the agy plugin: removed at every pass (else its hooks stay active)
OLD_GROK_INDEXES = ("agentkit-index-vault.md", "agentkit-index-prive.md")
RULE_INDEX = "rules/40-private-index.md"
INDEX_GROK = "agentkit-private-index.md"
STABLE = Path.home() / ".local" / "share" / "agentkit"   # stable path: link to the plugin root
BRIDGE_BIN = STABLE / "bin" / "agentkit-hook-bridge"
OPENCODE_BRIDGE_SRC = LIB_DIR / "agentkit-bridge.js"
# Install targets: the adapters that carry an `installation` section (agy, opencode).
VALID_TARGETS = {name for name, a in host.adapters().items() if a.get("installation")}


def agy_targets():
    return [(Path.home(), getpass.getuser(), os.environ.get("AGENTKIT_PROFILE", "personal"))]


def generate_index(profile="personal", journal=None, home=None):
    """Optional output of `<private>/bin/private-index` (ignored if missing, failing or carrying a secret)."""
    script = user_config.folder(home=home) / "bin" / "private-index"
    if not script.is_file():
        return None
    try:
        r = subprocess.run([str(script), "--profile", profile], capture_output=True, encoding="utf-8",
                           errors="replace", timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        if journal is not None:
            journal.append(f"private index ({profile}): failed ({e.__class__.__name__}), ignored")
        return None
    if r.returncode != 0:
        if journal is not None:
            journal.append(f"private index ({profile}): code {r.returncode}, ignored")
        return None
    if not r.stdout.strip():
        return None
    # The private-index script is the user's: its wording may be French or English.
    text = r.stdout
    for wording in ("ouvre (Read)", "open (Read)"):
        text = text.replace(wording, "read (read_file or cat)")
    if sync_lib.contains_secret(text):
        if journal is not None:
            journal.append(f"private index ({profile}) excluded: possible secret")
        return None
    return sync_lib.write_frontmatter({"trigger": "always_on"}, text)


def detect_opencode_target(mode):
    if mode == "1":
        return "opencodev1"
    if mode == "2":
        return "opencode"
    if not shutil.which("opencode"):
        return "opencode"
    try:
        r = subprocess.run(["opencode", "--version"], capture_output=True, text=True, timeout=5)
        if r.stdout.strip().startswith("1."):
            return "opencodev1"
    except (OSError, subprocess.SubprocessError):
        pass
    return "opencode"


def _event_timeout(hook_manifest, ev, floor):
    max_h = max((int(h.get("timeout") or 10) for h in hook_manifest.get("hooks", []) if h.get("event") == ev), default=0)
    return max(floor, max_h + 10) if max_h else floor


def agy_hooks_json(bridge_bin, hook_manifest):
    """hooks.json in Antigravity format (plugin root), timeouts derived from the manifest."""
    b = shlex.quote(str(bridge_bin))
    def cmd(ev):
        return f'{b} --from agy --event {ev} --manifest "./agentkit-hooks-manifest.json"'
    return {
        "agentkit-bridge": {
            "SessionStart": [{"type": "command", "command": cmd("SessionStart"), "timeout": _event_timeout(hook_manifest, "SessionStart", 15)}],
            "PreInvocation": [{"type": "command", "command": cmd("UserPromptSubmit"), "timeout": _event_timeout(hook_manifest, "UserPromptSubmit", 10)}],
            "PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": cmd("PreToolUse"), "timeout": _event_timeout(hook_manifest, "PreToolUse", 15)}]}],
            "PostToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": cmd("PostToolUse"), "timeout": _event_timeout(hook_manifest, "PostToolUse", 10)}]}],
        }
    }


def generate_agy(src_root, agy_prep, journal):
    agy_prep.mkdir(parents=True)
    r = subprocess.run(
        ["rulesync", "generate", "--targets", "antigravity-plugin",
         "--features", "rules,skills,subagents", "--output-roots", str(agy_prep)],
        cwd=src_root, capture_output=True, text=True, timeout=120,
    )
    if r.returncode != 0:
        raise SystemExit(f"rulesync antigravity-plugin failed: {r.stderr or r.stdout}")
    (agy_prep / "plugin.json").write_text(json.dumps({
        "name": PLUGIN_AGY,
        "displayName": "User's Claude config (agentkit + work)",
        "version": "2.0.0",
        "description": "Rules, skills, agents and hooks synced by sync-config-cli through rulesync.",
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    journal.append("generated agy (rulesync antigravity-plugin)")


def _prepare_agy_tree(agy_prep, base_dir, profile, is_same_user, index_text, hook_manifest, with_hooks):
    tree = base_dir / profile / PLUGIN_AGY
    tree.parent.mkdir(parents=True, exist_ok=True)
    tree.parent.chmod(0o755)
    shutil.copytree(agy_prep, tree)
    hooks_enabled = bool(with_hooks and is_same_user and hook_manifest.get("hooks"))
    # The SessionStart hook already injects the personal rules (outside a work context): no duplicate static copy.
    if profile != "personal" or (hooks_enabled and sync_lib.manifest_injects_personal(hook_manifest)):
        sync_lib.remove_personal_rules(tree / "rules")
    if index_text:
        (tree / RULE_INDEX).write_text(index_text, encoding="utf-8")
    # The hooks point to the current owner's ~/.claude: never exposed to another account.
    if hooks_enabled:
        (tree / "agentkit-hooks-manifest.json").write_text(
            json.dumps(hook_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        (tree / "hooks.json").write_text(
            json.dumps(agy_hooks_json(BRIDGE_BIN, hook_manifest), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    for p in [tree, *tree.rglob("*")]:
        p.chmod(0o755 if p.is_dir() else 0o644)
    return tree


def install_agy(agy_prep, tmp_root, index_by_profile, hook_manifest, with_hooks, journal, dry_run):
    current = getpass.getuser()
    bases = {"current": tmp_root / "agy-current", "other": tmp_root / "agy-other"}
    bases["current"].mkdir(mode=0o700, exist_ok=True)
    bases["other"].mkdir(mode=0o711, exist_ok=True)
    trees = {}
    for home, owner, profile in agy_targets():
        if not (home / ".gemini").is_dir():
            journal.append(f"agy target ignored (.gemini missing): {home}")
            continue
        same_user = owner == current
        key = (same_user, profile)
        if key not in trees:
            trees[key] = _prepare_agy_tree(
                agy_prep, bases["current" if same_user else "other"], profile,
                same_user, index_by_profile.get(profile), hook_manifest, with_hooks,
            )
        dest = home / ".gemini/config/plugins" / PLUGIN_AGY
        if dry_run:
            journal.append(f"dry run: would install {dest}")
            continue
        _remove_old_agy_plugin(dest.parent / OLD_AGY_PLUGIN, owner, same_user, journal)
        _sync_agy_dir(trees[key], dest, owner, same_user, profile, journal)


def _remove_old_agy_plugin(old, owner, same_user, journal):
    """Deletes the old folder of the agy plugin (`claude-asif`): its hooks target a bridge that no longer exists."""
    if not old.is_dir() or old.is_symlink():
        return
    if same_user:
        shutil.rmtree(old)
    else:
        subprocess.run(["runuser", "-u", owner, "--", "rm", "-r", str(old)], check=True)
    journal.append(f"removed the old agy plugin: {old}")


def _sync_agy_dir(tree, dest, owner, same_user, profile, journal):
    if same_user and not shutil.which("rsync"):
        if dest.is_symlink():
            dest.unlink()
        elif dest.exists():
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(tree, dest, symlinks=False)
        journal.append(f"installed agy: {dest} ({owner}, index {profile})")
        return
    prefix = [] if same_user else ["runuser", "-u", owner, "--"]
    subprocess.run([*prefix, "mkdir", "-p", str(dest.parent)], check=True)
    cmd = [*prefix, "rsync", "-r", "--checksum", "--delete", "--no-links"]
    if sys.platform == "linux":
        cmd += ["--itemize-changes", "--chmod=D755,F644"]
    cmd += [f"{tree}/", f"{dest}/"]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    changes = len([l for l in res.stdout.splitlines() if l.strip()])
    suffix = f", {changes} changes" if sys.platform == "linux" else ""
    journal.append(f"installed agy: {dest} ({owner}, index {profile}{suffix})")


def strip_jsonc(text):
    """Strips //, /* */ comments and trailing commas outside JSON strings (string-aware)."""
    out, i, n, in_str, esc = [], 0, len(text), False, False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            i += 1
        elif c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
        elif c == ",":
            # Skip the comma if the next non-blank, non-comment character is } or ]
            j = i + 1
            while j < n:
                if text[j] in " \t\r\n":
                    j += 1
                elif text[j] == "/" and j + 1 < n and text[j + 1] == "/":
                    j += 2
                    while j < n and text[j] != "\n":
                        j += 1
                elif text[j] == "/" and j + 1 < n and text[j + 1] == "*":
                    j += 2
                    while j + 1 < n and not (text[j] == "*" and text[j + 1] == "/"):
                        j += 1
                    j += 2
                else:
                    break
            if j < n and text[j] in "}]":
                i += 1
                continue
            out.append(c)
            i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def merge_opencode_jsonc(dest_jsonc, new_instructions, previously_managed, journal):
    """Updates `instructions` in opencode.jsonc; refuses to overwrite if the existing file is invalid."""
    current = {}
    if dest_jsonc.is_file():
        try:
            current = json.loads(strip_jsonc(dest_jsonc.read_text(encoding="utf-8")))
            if not isinstance(current, dict):
                raise ValueError("JSON object expected")
        except (OSError, ValueError) as e:
            journal.append(f"opencode.jsonc left as is (invalid JSONC: {e})")
            return False
    existing_rows = [x for x in (current.get("instructions") or []) if x not in set(previously_managed)]
    updated = {**current, "instructions": list(dict.fromkeys(existing_rows + list(new_instructions)))}
    dest_jsonc.parent.mkdir(parents=True, exist_ok=True)
    dest_jsonc.write_text(json.dumps(updated, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return True


def _is_subdir(path, root):
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _clean_stale_opencode(dest, old, new_files, new_dirs):
    for rel in set(old.get("files", [])) - set(new_files):
        p = dest / rel
        if _is_subdir(p, dest) and (p.is_file() or p.is_symlink()):
            p.unlink(missing_ok=True)
    for rel in set(old.get("dirs", [])) - set(new_dirs):
        p = dest / rel
        if _is_subdir(p, dest) and p.is_dir() and not p.is_symlink():
            shutil.rmtree(p)


def generate_and_install_opencode(src_root, tmp_root, target_oc, hook_manifest, with_hooks, personal_index, journal, dry_run):
    oc_home = tmp_root / "oc-home"
    oc_home.mkdir(parents=True)
    r = subprocess.run(
        ["rulesync", "generate", "--global", "--targets", target_oc, "--features", "rules,skills,subagents"],
        cwd=src_root, env={**os.environ, "HOME": str(oc_home)}, capture_output=True, text=True, timeout=120,
    )
    if r.returncode != 0:
        raise SystemExit(f"rulesync {target_oc} failed: {r.stderr or r.stdout}")

    gen = oc_home / ".config" / "opencode"
    if (gen / "agents").is_dir():
        for af in (gen / "agents").glob("*.md"):
            af.write_text(sync_lib.indent_yaml_lists(af.read_text(encoding="utf-8")), encoding="utf-8")
    if personal_index:
        (gen / "memories").mkdir(parents=True, exist_ok=True)
        _, idx_body = sync_lib.read_frontmatter(personal_index)
        (gen / "memories" / "40-private-index.md").write_text(idx_body, encoding="utf-8")

    instructions = []
    if (gen / "opencode.jsonc").is_file():
        try:
            instructions = json.loads(strip_jsonc((gen / "opencode.jsonc").read_text(encoding="utf-8"))).get("instructions") or []
        except (OSError, ValueError):
            pass
    if personal_index and "~/.config/opencode/memories/40-private-index.md" not in instructions:
        instructions.append("~/.config/opencode/memories/40-private-index.md")

    dest = Path.home() / ".config" / "opencode"
    if dry_run:
        nb_sk = len(list((gen / "skills").iterdir())) if (gen / "skills").is_dir() else 0
        nb_ag = len(list((gen / "agents").glob("*.md"))) if (gen / "agents").is_dir() else 0
        nb_me = len(list((gen / "memories").glob("*.md"))) if (gen / "memories").is_dir() else 0
        journal.append(f"dry run: would install OpenCode ({target_oc}) into {dest} ({nb_me} rules, {nb_sk} skills, {nb_ag} agents)")
        return

    manifest_path = STATE / "opencode-manifest.json"
    old = {"files": [], "dirs": [], "instructions": []}
    if manifest_path.is_file():
        try:
            old = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass

    new_files, new_dirs = [], []
    dest.mkdir(parents=True, exist_ok=True)
    if (gen / "AGENTS.md").is_file():
        shutil.copy2(gen / "AGENTS.md", dest / "AGENTS.md")
        new_files.append("AGENTS.md")
    for sub in ("memories", "agents"):
        if (gen / sub).is_dir():
            (dest / sub).mkdir(parents=True, exist_ok=True)
            for f in sorted((gen / sub).glob("*.md")):
                shutil.copy2(f, dest / sub / f.name)
                new_files.append(f"{sub}/{f.name}")
    if (gen / "skills").is_dir():
        (dest / "skills").mkdir(parents=True, exist_ok=True)
        for d in sorted((gen / "skills").iterdir()):
            if not d.is_dir():
                continue
            target_dir = dest / "skills" / d.name
            if target_dir.is_symlink():
                target_dir.unlink()
            elif target_dir.exists():
                shutil.rmtree(target_dir)
            shutil.copytree(d, target_dir, symlinks=False)
            new_dirs.append(f"skills/{d.name}")
    if with_hooks and hook_manifest.get("hooks") and OPENCODE_BRIDGE_SRC.is_file():
        (dest / "plugins").mkdir(parents=True, exist_ok=True)
        shutil.copy2(OPENCODE_BRIDGE_SRC, dest / "plugins" / "agentkit-bridge.js")
        new_files.append("plugins/agentkit-bridge.js")
        (dest / "agentkit-hooks-manifest.json").write_text(
            json.dumps(hook_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        new_files.append("agentkit-hooks-manifest.json")

    _clean_stale_opencode(dest, old, new_files, new_dirs)
    cfg = dest / "opencode.jsonc" if (dest / "opencode.jsonc").is_file() or not (dest / "opencode.json").is_file() else dest / "opencode.json"
    merge_opencode_jsonc(cfg, instructions, old.get("instructions", []), journal)
    manifest_path.write_text(json.dumps({
        "files": sorted(new_files), "dirs": sorted(new_dirs), "instructions": instructions,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    journal.append(
        f"installed OpenCode ({target_oc}): {dest} ({len(new_dirs)} skills, "
        f"{len([f for f in new_files if f.startswith('agents/')])} agents, {len(instructions)} instructions)"
    )


def install_stable_path(plugin_root, dry_run, journal):
    """~/.local/share/agentkit -> plugin root (read by launchd, SwiftBar, bots, agy, OpenCode: outside Claude Code)."""
    if str(STABLE).startswith(str(plugin_root)):
        return
    if STABLE.is_symlink() and STABLE.resolve() == plugin_root.resolve():
        return
    if STABLE.exists() and not STABLE.is_symlink():
        journal.append(f"stable path: {STABLE} is a real folder or file, left as is")
        return
    journal.append(f"stable path: {STABLE} -> {plugin_root}")
    if dry_run:
        return
    STABLE.parent.mkdir(parents=True, exist_ok=True)
    if STABLE.is_symlink():
        STABLE.unlink()
    STABLE.symlink_to(plugin_root.resolve())


def _install_agy(args, src_root, tmp_root, index_by_profile, hook_manifest, journal):
    agy_prep = tmp_root / "agy-prep"
    generate_agy(src_root, agy_prep, journal)
    install_agy(agy_prep, tmp_root, index_by_profile, hook_manifest, not args.no_hooks, journal, args.dry_run)


def _install_opencode(args, src_root, tmp_root, index_by_profile, hook_manifest, journal):
    target_oc = detect_opencode_target(args.opencode_version)
    hooks_enabled = bool(not args.no_hooks and hook_manifest.get("hooks") and OPENCODE_BRIDGE_SRC.is_file()
                        and sync_lib.manifest_injects_personal(hook_manifest))
    oc_src = tmp_root / "src-opencode"
    shutil.copytree(src_root, oc_src)
    if os.environ.get("AGENTKIT_PROFILE", "personal") != "personal" or hooks_enabled:
        sync_lib.remove_personal_rules(oc_src / ".rulesync" / "rules")
    generate_and_install_opencode(
        oc_src, tmp_root, target_oc, hook_manifest, not args.no_hooks,
        index_by_profile.get("personal"), journal, args.dry_run,
    )


# --- Grok (untried): rules, config block -------------------------------------------------------------------------

RULE_MARKER = "<!-- agentkit: generated by bin/installer.py, do not edit -->"
# Markers written by earlier versions: data used to recognize and clean up their files.
OLD_RULE_MARKERS = ("<!-- agentkit : généré par bin/installer.py, ne pas éditer -->",)
ALL_RULE_MARKERS = (RULE_MARKER,) + OLD_RULE_MARKERS
BLOCK_START = "# >>> agentkit mcp"
BLOCK_END = "# <<< agentkit mcp"
GROK_RULE_PLUGINS = ("agentkit",)   # the plugins whose rules go into ~/.grok/rules/


def _rule_body(text):
    return sync_lib.read_frontmatter(text)[1].strip() + "\n" if text.startswith("---") else text.strip() + "\n"


def _load_context(root):
    """The plugin's hooks/context.py module (rule selection: paths, if-path, on-demand); None if missing."""
    path = Path(root) / "hooks" / "context.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("context_%s" % abs(hash(str(path))), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def grok_rules(plugins, profile, journal):
    """[(file, text, rule name)]: `common` rules (+ `personal` in the personal profile) of agentkit, plus the index of
    on-demand rules. The channel is not part of it: it changes from one session to the next, it goes through the note
    of the first tool call (hooks/courier.py)."""
    contexts = ("common", "personal") if profile == "personal" else ("common",)
    output = []
    for plugin, root in plugins:
        if plugin not in GROK_RULE_PLUGINS:
            continue
        mod = _load_context(root)
        if mod is None:
            journal.append("grok: %s has no hooks/context.py, rules not written" % plugin)
            continue
        entries = [(n, x) for n, x in mod.rules(root, contexts)]
        entries += [("on-demand", x) for _, x in mod.on_demand_index(mod.on_demand_rules(root, contexts), root)]
        for name, text in entries:
            text = _rule_body(text).replace(str(root), str(STABLE))
            file = "%s-%s.md" % (plugin, re.sub(r"\.md$", "", name).replace("/", "-"))
            if sync_lib.contains_secret(text):
                journal.append("grok: rule excluded (possible secret): %s" % file)
                continue
            output.append((file, text, name))
    return output


def claude_dir():
    """Claude Code config folder: CLAUDE_CONFIG_DIR (Orca profile) if set, else ~/.claude."""
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or CLAUDE_DIR)


def grok_style(plugins, journal, config=None):
    """[(file, text, name)]: Claude's active output style (`outputStyle` of settings.json), as a rule for Grok, which has
    no output styles. `plugin:name` = output-styles/name.md of the plugin; `name` = output-styles/ of the config."""
    config = Path(config) if config else claude_dir()
    try:   # only the current profile: never the style of another profile
        name = str(json.loads((config / "settings.json").read_text(encoding="utf-8")).get("outputStyle") or "")
    except (OSError, ValueError):
        name = ""
    if not name or name.lower() == "default":
        return []
    plugin, _, short = name.rpartition(":")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", short):
        journal.append("grok: output style %r rejected (invalid name)" % name)
        return []
    root = dict(plugins).get(plugin) if plugin else config
    path = Path(root) / "output-styles" / ("%s.md" % short) if root else None
    if not path or not path.is_file():
        journal.append("grok: output style %s not found, not written" % name)
        return []
    body = _rule_body(path.read_text(encoding="utf-8"))
    return [("agentkit-style-%s.md" % re.sub(r"[^A-Za-z0-9_-]", "-", short),
             "# Output style: %s\n\nAll your answers follow this style.\n\n%s" % (short, body), "style-" + short)]


def claude_rules(home):
    """(names, bodies) of the rules in the rules folder of ~/.claude: Grok reads them too, they must not be given to it twice."""
    names, bodies = set(), set()
    for f in sorted((Path(home) / ".claude" / "rules").rglob("*.md")):
        try:
            bodies.add(_rule_body(f.read_text(encoding="utf-8")))
            names.add(f.stem)
        except OSError:
            continue
    return names, bodies


def install_grok_rules(files, dest, home, dry_run, journal):
    """Writes the rules into `dest`; skips those the rules folder of ~/.claude already has (same name or same text); removes
    the files of a previous pass (recognized by their marker) that are no longer wanted."""
    names, bodies = claude_rules(home)
    wanted, skipped = {}, []
    for file, text, name in files:
        stem = re.sub(r"\.md$", "", name.split("/")[-1])
        if stem in names or text in bodies:
            skipped.append(name)
        else:
            wanted[file] = RULE_MARKER + "\n" + text
    stale = []
    if dest.is_dir():
        for f in sorted(dest.glob("*.md")):
            try:
                old = f.read_text(encoding="utf-8")
            except OSError:
                continue
            if old.startswith(ALL_RULE_MARKERS) and f.name not in wanted:
                stale.append(f)
    if not dry_run:
        dest.mkdir(parents=True, exist_ok=True)
        for f in stale:
            f.unlink()
        for file, text in wanted.items():
            (dest / file).write_text(text, encoding="utf-8")
    verb = "would write" if dry_run else "wrote"
    journal += ["grok: %s %s" % (verb, dest / f) for f in sorted(wanted)]
    journal += ["grok: removing %s (no longer wanted)" % f for f in stale]
    if skipped:
        journal.append("grok: %d rule(s) already in the rules folder of ~/.claude, not repeated (%s)" % (len(skipped), ", ".join(skipped)))
    return sorted(wanted)


def _toml_key(key):
    return key if re.fullmatch(r"[A-Za-z0-9_-]+", key) else json.dumps(key, ensure_ascii=False)


def _toml_value(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, dict):
        return "{ " + ", ".join("%s = %s" % (_toml_key(str(k)), _toml_value(x)) for k, x in v.items()) + " }" if v else "{}"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    return json.dumps(str(v), ensure_ascii=False)


def toml_server(name, conf):
    """`[mcp_servers.<name>]` table (07-mcp-servers.md:19) of a server of ~/.claude.json; None if neither command nor url."""
    if not isinstance(conf, dict):
        return None
    if conf.get("command"):
        fields = [("command", conf["command"]), ("args", conf.get("args") or []), ("env", conf.get("env") or {})]
    elif conf.get("url"):
        fields = [("url", conf["url"]), ("headers", conf.get("headers") or {})]
    else:
        return None
    return "\n".join(["[mcp_servers.%s]" % _toml_key(name)] + ["%s = %s" % (k, _toml_value(v)) for k, v in fields if v not in ({}, [])])


def claude_servers(home, journal):
    """{name: conf} of `mcpServers` in ~/.claude.json; {} if it is missing or unreadable."""
    f = Path(home) / ".claude.json"
    if not f.is_file():
        return {}
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        servers = data.get("mcpServers") or {}
        return servers if isinstance(servers, dict) else {}
    except (OSError, ValueError):
        journal.append("grok: ~/.claude.json unreadable, no MCP server copied")
        return {}


def subagent_models(root, plugin="agentkit"):
    """[(agent, tier, grok id or None)]: the tier of each agent of the plugin (`model` field of its claude column, mapped
    back to a tier through models.json), the id in the grok column. Keys of [subagents.models]: the name Grok gives to a
    plugin's agent, "plugin:agent" (Grok log, 2026-12-21: a bare key is never applied)."""
    try:
        models = json.loads((Path(root) / "models.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    columns = models.get("columns") or {}
    inverse = {v: k for k, v in (columns.get("claude") or {}).items() if v}
    output = []
    for f in sorted((Path(root) / "agents").glob("*.md")):
        data = sync_lib.read_frontmatter(f.read_text(encoding="utf-8"))[0]
        tier = inverse.get(str(data.get("model") or ""))
        if data.get("name") and tier:
            output.append(("%s:%s" % (plugin, data["name"]), tier, (columns.get("grok") or {}).get(tier)))
    return output


def grok_config_block(servers, agents, text_outside_block, journal):
    """Text of the marked block: [subagents.models] (unless the table exists outside the block) then the wanted MCP servers
    (except a name already defined outside the block). Never read as TOML (no tomllib in 3.9): everything between the
    markers is rewritten."""
    lines = [BLOCK_START, "# Rewritten at every pass of bin/installer.py: do not edit between these markers."]
    if agents and re.search(r"(?m)^\[subagents\.models\]", text_outside_block):
        journal.append("grok: [subagents.models] already defined outside the block, left as is")
    elif agents:
        lines += ["", "[subagents.models]"]
        for name, tier, ident in agents:
            lines.append('%s = %s' % (_toml_key(name), json.dumps(ident)) if ident else
                          "# %s: tier %s, to read from `grok models` (lot F)" % (name, tier))
    for name, conf in sorted(servers.items()):
        table = toml_server(name, conf)
        if table is None:
            journal.append("grok: MCP server %s has neither command nor url, skipped" % name)
        elif re.search(r"(?m)^\[mcp_servers\.(%s|\"%s\")(\.[^\]]*)?\]" % (re.escape(name), re.escape(name)), text_outside_block):
            journal.append("grok: MCP server %s already defined outside the block, skipped" % name)
        else:
            lines += ["", table]
    return "\n".join(lines + [BLOCK_END]) + "\n"


def without_block(text):
    """(text without the marked block, block present)."""
    m = re.search(r"(?ms)^%s\n.*?^%s\n?" % (re.escape(BLOCK_START), re.escape(BLOCK_END)), text)
    return (text[:m.start()] + text[m.end():], True) if m else (text, False)


def install_config_block(path, servers, agents, dry_run, journal):
    """Rewrites the marked block of ~/.grok/config.toml (creates it at the end of the file on the first pass). Mode 0600:
    it may carry MCP server tokens, under $HOME only."""
    old = path.read_text(encoding="utf-8") if path.is_file() else ""
    outside, present = without_block(old)
    bloc = grok_config_block(servers, agents, outside, journal)
    if present:
        m = re.search(r"(?ms)^%s\n.*?^%s\n?" % (re.escape(BLOCK_START), re.escape(BLOCK_END)), old)
        new_value = old[:m.start()] + bloc + old[m.end():]
    else:
        new_value = old + ("\n" if old and not old.endswith("\n\n") else "") + bloc
    journal.append("grok: %s %s (%d MCP server(s), %d agent(s) in [subagents.models])" % (
        "would write the block of" if dry_run else "wrote the block of", path, bloc.count("[mcp_servers."),
        sum(1 for a in agents if a[2])))
    if dry_run or new_value == old:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new_value, encoding="utf-8")
    path.chmod(0o600)


def refresh_grok_index(home, journal, profile=None):
    """Fast pass (run-installer.sh, at every startup): rewrites only the private index of ~/.grok/rules/, which the full
    pass (once an hour) would let go stale. Nothing if Grok has no installed rules yet. Grok reads its rules before its
    hooks: the index written here serves the next Grok session."""
    dest = Path(home) / ".grok" / "rules"
    # "index-prive": rule name of earlier versions, a user may still have copied it.
    if not dest.is_dir() or {"private-index", "index-prive"} & claude_rules(home)[0]:
        return False
    for old_name in OLD_GROK_INDEXES:
        old = dest / old_name
        if old.is_file():
            try:
                if old.read_text(encoding="utf-8").startswith(ALL_RULE_MARKERS):
                    old.unlink()
                    journal.append("grok: old index removed")
            except OSError:
                pass
    text = generate_index(profile or os.environ.get("AGENTKIT_PROFILE", "personal"), journal, home=home)
    if not text:
        journal.append("grok: private index not refreshed (missing or possible secret)")
        return False
    target = dest / INDEX_GROK
    content = RULE_MARKER + "\n" + _rule_body(text)
    try:
        if target.read_text(encoding="utf-8") == content:
            return False
    except OSError:
        pass
    tmp = target.with_name("%s.%d.tmp" % (target.name, os.getpid()))
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(target)
    journal.append("grok: private index refreshed")
    return True


def _install_grok(args, src_root, tmp_root, index_by_profile, hook_manifest, journal):
    home = Path.home()
    profile = os.environ.get("AGENTKIT_PROFILE", "personal")
    plugins = list(getattr(args, "discovered_plugins", None) or [])
    if "agentkit" not in dict(plugins):
        plugins.insert(0, ("agentkit", LIB_DIR.parent))
    files = grok_rules(plugins, profile, journal) + grok_style(plugins, journal)
    index = index_by_profile.get(profile)
    if index:
        files.append((INDEX_GROK, _rule_body(index), "private-index"))
    install_grok_rules(files, home / ".grok" / "rules", home, args.dry_run, journal)
    has_claude = (home / ".claude.json").is_file()
    servers = claude_servers(home, journal) if (args.grok_mcp or not has_claude) else {}
    if has_claude and not args.grok_mcp:
        journal.append("grok: ~/.claude.json present, Grok already reads it: no MCP server copied (--grok-mcp to copy them)")
    install_config_block(home / ".grok" / "config.toml", servers, subagent_models(dict(plugins)["agentkit"]), args.dry_run, journal)
    journal.append("grok: plugin (hooks) not installed here: `grok plugin install <repo>#grok --trust` (hooks inactive without trust)")


# --- pi: local package (pi/ of the plugin, through the stable path) and usual keys -----------------------------------

PI_KEYBINDINGS = {
    "app.thinking.cycle": "alt+t",           # shift+tab: plan mode
    "app.thinking.toggle": "ctrl+alt+t",     # ctrl+t: task list
    "app.tree.filter.noTools": "alt+shift+t",   # same ctrl+t key, in /tree
    "app.model.select": ["ctrl+l", "alt+p"],
}


def _merge_json(path, change, dry_run, journal):
    """Applies `change(dict) -> bool` to a JSON file; an unreadable file is left as is."""
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        if not isinstance(data, dict):
            raise ValueError("object expected")
    except (OSError, ValueError) as e:
        journal.append(f"pi: {path} left as is ({e})")
        return
    if not change(data):
        return
    journal.append(f"pi: {path} updated")
    if dry_run:
        return
    real = path.resolve()   # a link (dotfiles) stays a link
    real.parent.mkdir(parents=True, exist_ok=True)
    tmp = real.with_name(f"{real.name}.{os.getpid()}.tmp")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    if real.is_file():
        shutil.copymode(real, tmp)
    os.replace(tmp, real)


def install_pi(home, dry_run, journal, stable=None):
    """Declares the package in ~/.pi/agent/settings.json and adds the missing keys; changes no existing setting."""
    agent = Path(home) / ".pi" / "agent"
    if not agent.is_dir():
        journal.append("pi: ~/.pi/agent missing, nothing to install")
        return
    package = str((stable or STABLE) / "pi")

    def settings(d):
        packages = d.setdefault("packages", [])
        if not isinstance(packages, list) or any((p.get("source") if isinstance(p, dict) else p) == package for p in packages):
            return False
        packages.append(package)
        return True

    def keybindings(d):
        missing = {k: v for k, v in PI_KEYBINDINGS.items() if k not in d}
        d.update(missing)
        return bool(missing)

    _merge_json(agent / "settings.json", settings, dry_run, journal)
    _merge_json(agent / "keybindings.json", keybindings, dry_run, journal)


def _install_pi(args, src_root, tmp_root, index_by_profile, hook_manifest, journal):
    install_pi(Path.home(), args.dry_run, journal)


def _install_codex(args, src_root, tmp_root, index_by_profile, hook_manifest, journal):
    profile = os.environ.get("AGENTKIT_PROFILE", "personal")
    hooks_enabled = bool(not args.no_hooks and hook_manifest.get("hooks")
                         and sync_lib.manifest_injects_personal(hook_manifest))
    codex_src = tmp_root / "src-codex"
    shutil.copytree(src_root, codex_src)
    if profile != "personal" or hooks_enabled:
        sync_lib.remove_personal_rules(codex_src / ".rulesync" / "rules")
    index = index_by_profile.get(profile)
    body = sync_lib.read_frontmatter(index)[1] if index else ""
    codex_target.install(codex_src, tmp_root, STATE, BRIDGE_BIN, hook_manifest, not args.no_hooks, body, journal,
                         args.dry_run)


WITHOUT_RULESYNC = {"grok", "pi"}   # targets that read the plugins directly
INSTALLERS = {"agy": _install_agy, "opencode": _install_opencode, "grok": _install_grok, "pi": _install_pi,
              "codex": _install_codex}   # one install function per install target


def default_targets(home=None):
    """Targets of a pass without --targets (the one of run-installer.sh): agy and OpenCode, plus grok, pi and Codex if
    installed."""
    home = Path(home) if home else Path.home()
    grok = shutil.which("grok") or (home / ".grok" / "bin" / "grok").is_file()
    codex = shutil.which("codex") or (home / ".codex" / "config.toml").is_file()
    return ("agy,opencode" + (",grok" if grok else "") + (",pi" if (home / ".pi" / "agent").is_dir() else "")
            + (",codex" if codex else ""))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Syncs the Claude config (agentkit + work plugins) to agy and OpenCode")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--targets", default=None,
                        help="Comma-separated list: agy,opencode,grok,pi,codex (default: agy,opencode, plus grok, pi and codex if installed)")
    parser.add_argument("--opencode-version", default="auto", choices=("auto", "1", "2"))
    parser.add_argument("--plugins", default="", help="Restrict to the named plugins (e.g. agentkit,atm,qa)")
    parser.add_argument("--no-hooks", action="store_true")
    parser.add_argument("--index-grok", action="store_true", help="rewrite only the private index of ~/.grok/rules/ (fast pass)")
    parser.add_argument("--grok-mcp", action="store_true", help="copy the MCP servers of ~/.claude.json into ~/.grok/config.toml (Grok already reads them as long as ~/.claude.json exists)")
    args = parser.parse_args(argv)

    if args.index_grok:
        journal = []
        refresh_grok_index(Path.home(), journal)
        print("\n".join(journal))
        return
    targets = [t.strip() for t in (args.targets or default_targets()).split(",") if t.strip()]
    unknown = [t for t in targets if t not in VALID_TARGETS]
    if unknown:
        raise SystemExit(f"unknown target(s): {', '.join(unknown)} (expected: {', '.join(sorted(VALID_TARGETS))})")
    needs_rulesync = bool(set(targets) - WITHOUT_RULESYNC)
    if needs_rulesync and not shutil.which("rulesync"):
        raise SystemExit("rulesync not found: install it (`brew tap dyoshikawa/rulesync https://github.com/dyoshikawa/rulesync && brew install rulesync`).")

    plugin_filter = [p.strip() for p in args.plugins.split(",") if p.strip()] or None
    journal = []

    STATE.mkdir(parents=True, exist_ok=True)
    STATE.chmod(0o711)
    lock = open(STATE / "lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("the agentkit installer is already running")

    install_stable_path(LIB_DIR.parent, args.dry_run, journal)
    plugins = sync_lib.discover_plugins(CLAUDE_DIR, filtering=plugin_filter)
    journal.append("source plugins: " + (", ".join(f"{n} ({p})" for n, p in plugins) or "none"))
    args.discovered_plugins = plugins

    with tempfile.TemporaryDirectory(dir=STATE) as tmp:
        tmp_root = Path(tmp)
        tmp_root.chmod(0o711)
        src_root = tmp_root / "src"
        src_root.mkdir(mode=0o700)

        counts = None
        if needs_rulesync:   # the grok target reads the plugins directly: no staging, no rulesync
            counts = sync_lib.build_rulesync_staging(src_root, CLAUDE_DIR, plugins, journal)
            sync_lib.purge_secrets(src_root, journal)

        wanted_profiles = {c[2] for c in agy_targets()} | {"personal"}
        index_by_profile = {prof: generate_index(prof, journal) for prof in wanted_profiles}

        hook_manifest = sync_lib.build_hook_manifest(CLAUDE_DIR, plugins)
        journal.append(f"hooks manifest: {len(hook_manifest['hooks'])} hooks")

        for target in sorted(targets, key=lambda c: c != "agy"):   # agy first, as before
            INSTALLERS[target](args, src_root, tmp_root, index_by_profile, hook_manifest, journal)

    journal.insert(0, f"agentkit installer: {counts['rules']} rules, {counts['skills']} skills, {counts['agents']} agents"
                   if counts else "agentkit installer: target(s) " + ", ".join(targets))
    if not args.dry_run:
        (STATE / "report.txt").write_text("\n".join(journal) + "\n", encoding="utf-8")
        (STATE / "report.txt").chmod(0o600)
    print("\n".join(journal))


if __name__ == "__main__":
    main()
