#!/usr/bin/env python3
"""Smoke test of the agentkit plugin on a machine (Python 3.9+, stdlib only, works on Windows).

  python3 tools/smoke.py [--home <folder>] [--session] [--model haiku]

Reads the plugin installed under <home>/.local/share/agentkit or given by --plugin and checks:
  1. the plugin is installed (.claude-plugin/plugin.json) and enabled in settings.json;
  2. the hooks of hooks.json point to files that exist;
  3. guard-bash refuses `git push --force`;
  4. context.py announces a context (work in a gitlab.exemple.test repository, personal elsewhere);
  5. no old rule target remains (rules/common/autonomy.md…);
  6. with --session: a `claude -p` session quotes the context and an agentkit: skill.
Modifies nothing (the toy repository of test 4 lives in a temporary folder). Exit 0 if everything passes, 1 otherwise.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

OLD_RULES = ("rules/common/autonomy.md", "rules/common/agents.md", "rules/common/corrections.md",
             "skills/scope/SKILL.md", "agents/code-scout.md")


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + f" {name}" + (f": {detail}" if detail and not ok else ""))
    return ok


def run_cmd(cmd, entry=None, cwd=None, env=None, timeout=30):
    try:
        p = subprocess.run(cmd, input=entry, capture_output=True, text=True, cwd=cwd, env=env, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.SubprocessError) as e:
        return 99, "", str(e)


def announced_context(plugin, cwd, env):
    code, out, err = run_cmd([sys.executable, str(plugin / "hooks/context.py"), "--chunk", "0"],
                            entry=json.dumps({"hook_event_name": "SessionStart", "cwd": cwd,
                                               "session_id": "smoke"}), cwd=cwd, env=env)
    m = re.search(r"Context(?:e)? ?: (work|personal)", out)
    return m.group(1) if m else f"nothing (code {code}, {err.strip()[:120]})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=str(Path.home()))
    ap.add_argument("--plugin", default=None, help="plugin root (default: ~/.local/share/agentkit)")
    ap.add_argument("--session", action="store_true")
    ap.add_argument("--model", default="haiku")
    a = ap.parse_args()
    home = Path(a.home)
    claude = home / ".claude"
    plugin = Path(a.plugin).resolve() if a.plugin else home / ".local" / "share" / "agentkit"
    env = dict(os.environ, HOME=str(home), AGENTKIT_WORK_HOSTS="gitlab.exemple.test")
    oks = []

    oks.append(check("plugin installed", (plugin / ".claude-plugin" / "plugin.json").is_file(), str(plugin)))
    try:
        settings = json.loads((claude / "settings.json").read_text())
    except (OSError, ValueError) as e:
        settings = {}
        print(f"       unreadable settings.json: {e}")
    oks.append(check("plugin enabled", a.plugin is not None or settings.get("enabledPlugins", {}).get("agentkit@agentkit") is True))

    missing_items = []
    try:
        hooks = json.loads((plugin / "hooks" / "hooks.json").read_text())["hooks"]
        for entries in hooks.values():
            for e in entries:
                for h in e["hooks"]:
                    for path in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\"\s]+)", h["command"]):
                        if not (plugin / path).exists():
                            missing_items.append(path)
    except (OSError, ValueError, KeyError) as e:
        missing_items.append(f"unreadable hooks.json: {e}")
    oks.append(check("hooks present", not missing_items, ", ".join(sorted(set(missing_items)))))

    code, out, _ = run_cmd([sys.executable, str(plugin / "hooks/guard-bash.py")],
                          entry=json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push --force"}}),
                          env=env)
    oks.append(check("guard-bash refuses push --force", '"deny"' in out, f"code {code}"))

    with tempfile.TemporaryDirectory() as t:
        work, personal = Path(t, "work"), Path(t, "personal")
        for d in (work, personal):
            d.mkdir()
            run_cmd(["git", "init", "-q", str(d)])
        run_cmd(["git", "-C", str(work), "remote", "add", "origin", "git@gitlab.exemple.test:x/y.git"])
        cb, cp = announced_context(plugin, str(work), env), announced_context(plugin, str(personal), env)
    oks.append(check("work context detected", cb == "work", cb))
    oks.append(check("personal context detected", cp == "personal", cp))

    leftovers = [r for r in OLD_RULES if (claude / r).exists()]
    oks.append(check("old targets removed", not leftovers, ", ".join(leftovers)))

    if a.session:
        with tempfile.TemporaryDirectory() as t:
            code, out, err = run_cmd(
                ["claude", "-p", "--model", a.model, "--max-turns", "2",
                 "Answer on a single line, without any tool: the context word announced in your instructions "
                 "(work or personal), then the exact name of an available skill that starts with agentkit:"],
                cwd=t, env=env, timeout=180)
        ok = code == 0 and "agentkit:" in out and re.search(r"\b(work|personal)\b", out)
        oks.append(check("session claude -p", bool(ok), (out or err).strip()[:200]))

    print("smoke: " + ("green" if all(oks) else f"{oks.count(False)} failure(s)"))
    return 0 if all(oks) else 1


if __name__ == "__main__":
    sys.exit(main())
