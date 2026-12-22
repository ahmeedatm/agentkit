"""Tests of hooks/user_config.py and of the reading of the private folder by hooks/context.py.
Stdlib unittest, Python 3.9; everything lives in temporary folders."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("context.py")
PRIVATE = Path(__file__).with_name("user_config.py")
spec = importlib.util.spec_from_file_location("agentkit_private", PRIVATE)
user_config = importlib.util.module_from_spec(spec)
spec.loader.exec_module(user_config)

GIT = shutil.which("git")


def git(folder, *args):
    subprocess.run([GIT, "-C", str(folder)] + list(args), check=True, capture_output=True)


class TestPrivateDir(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.home = self.tmp / "home"
        self.home.mkdir()

    def test_default_dir_and_env_variable(self):
        self.assertEqual(user_config.folder({}, home=str(self.home)), self.home / ".config" / "agentkit")
        self.assertEqual(user_config.folder({"AGENTKIT_CONFIG": "/x/y"}, home=str(self.home)), Path("/x/y"))
        self.assertEqual(user_config.folder({"AGENTKIT_CONFIG": "  "}, home=str(self.home)), self.home / ".config" / "agentkit")
        self.assertEqual(user_config.folder({"AGENTKIT_CONFIG": "~/conf"}, home=str(self.home)), self.home / "conf")

    def test_unreadable_text_and_json_are_ignored(self):
        f = self.tmp / "ok.json"
        f.write_text('{"a": 1}', encoding="utf-8")
        self.assertEqual(user_config.read_text_file(f), '{"a": 1}')
        self.assertEqual(user_config.read_json(f), {"a": 1})
        self.assertIsNone(user_config.read_text_file(self.tmp))
        self.assertIsNone(user_config.read_text_file(self.tmp / "absent"))
        self.assertIsNone(user_config.read_json(self.tmp))
        f.write_text("{broken", encoding="utf-8")
        self.assertIsNone(user_config.read_json(f))

    def test_rules_files_sorted_without_subdirs_or_other_extensions(self):
        rules = self.tmp / "config" / "rules"
        (rules / "personal").mkdir(parents=True)
        (rules / "b.md").write_text("b\n", encoding="utf-8")
        (rules / "a.md").write_text("a\n", encoding="utf-8")
        (rules / "note.txt").write_text("n\n", encoding="utf-8")
        (rules / "personal" / "c.md").write_text("c\n", encoding="utf-8")
        self.assertEqual([n for n, _ in user_config.rules_files(rules.parent)], ["a.md", "b.md"])
        file = self.tmp / "config-file"
        file.write_text("x", encoding="utf-8")
        self.assertEqual(user_config.rules_files(file), [])

    def test_personal_plugin_enabled_in_session_settings(self):
        claude = self.home / ".claude"
        claude.mkdir()
        settings = claude / "settings.json"
        self.assertFalse(user_config.personal_plugin_active({}, str(self.home)))
        settings.write_text(json.dumps({"enabledPlugins": {user_config.PERSONAL_PLUGIN: True}}), encoding="utf-8")
        self.assertTrue(user_config.personal_plugin_active({}, str(self.home)))
        settings.write_text(json.dumps({"enabledPlugins": {user_config.PERSONAL_PLUGIN: False}}), encoding="utf-8")
        self.assertFalse(user_config.personal_plugin_active({}, str(self.home)))
        settings.write_text("{broken", encoding="utf-8")
        self.assertFalse(user_config.personal_plugin_active({}, str(self.home)))
        other = self.tmp / "config-claude"
        other.mkdir()
        (other / "settings.json").write_text(json.dumps({"enabledPlugins": {user_config.PERSONAL_PLUGIN: True}}), encoding="utf-8")
        self.assertTrue(user_config.personal_plugin_active({"CLAUDE_CONFIG_DIR": str(other)}, str(self.home)))

    def test_personal_rules_ignored_when_personal_plugin_active(self):
        config = self.tmp / "config"
        (config / "rules" / "personal").mkdir(parents=True)
        (config / "rules" / "personal" / "x.md").write_text("X\n", encoding="utf-8")
        self.assertEqual([n for n, _ in user_config.personal_rules(config, {}, str(self.home))], ["x.md"])
        (self.home / ".claude").mkdir()
        (self.home / ".claude" / "settings.json").write_text(
            json.dumps({"enabledPlugins": {user_config.PERSONAL_PLUGIN: True}}), encoding="utf-8")
        self.assertEqual(user_config.personal_rules(config, {}, str(self.home)), [])


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.plugin = self.tmp / "plugin"
        (self.plugin / "hooks").mkdir(parents=True)
        for name in ("context.py", "user_config.py"):
            shutil.copy(str(Path(__file__).with_name(name)), str(self.plugin / "hooks" / name))
        for ctx, names in (("common", ("a.md", "b.md")), ("personal", ("p.md",)), ("work", ("w.md",))):
            (self.plugin / "rules" / ctx).mkdir(parents=True)
            for n in names:
                marker = n[:-3].upper()
                (self.plugin / "rules" / ctx / n).write_text(
                    "# %s/%s\nPUBLIC_%s_%s\n" % (ctx, n, ctx.upper(), marker), encoding="utf-8")
        (self.plugin / "rules" / "channel").mkdir()
        for c in ("orca", "terminal"):
            (self.plugin / "rules" / "channel" / ("%s.md" % c)).write_text(
                "# channel/%s\nPUBLIC_CHANNEL_%s\n" % (c, c.upper()), encoding="utf-8")
        (self.plugin / "work-dirs.txt").write_text("# work folders\n~/job\n", encoding="utf-8")
        self.config = self.tmp / "config"

    def write_private(self, rel, text):
        path = self.config / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def run_cmd(self, cwd=None, env=None):
        base = {k: v for k, v in os.environ.items()
                if not (k.startswith(("ORCA_", "T3CODE_"))
                        or k in ("CLAUDE_CODE_ENTRYPOINT", "TERM_PROGRAM", "AGENTKIT_CONFIG", "CLAUDE_CONFIG_DIR",
                                 "AGENTKIT_WORK_HOSTS"))}
        full_env = dict(base, HOME=str(self.home), **(env or {}))
        payload = json.dumps({"hook_event_name": "SessionStart", "session_id": "s1",
                             "cwd": str(cwd or self.tmp)})
        p = subprocess.run([sys.executable, str(self.plugin / "hooks" / "context.py"), "--all"],
                           input=payload, capture_output=True, text=True, env=full_env, cwd=str(self.tmp))
        output = json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"] if p.stdout.strip() else None
        return p, output

    def repo(self, name, remote=None):
        d = self.tmp / name
        d.mkdir(parents=True, exist_ok=True)
        git(d, "init", "-q")
        if remote:
            git(d, "remote", "add", "origin", remote)
        return d


class TestPrivateContext(Base):
    def test_absent_or_file_gives_same_output_exit_0_no_mention(self):
        p0, ref = self.run_cmd()
        self.assertEqual(p0.returncode, 0, p0.stderr)
        self.assertTrue(ref.startswith("Context: personal ("))
        absent = self.tmp / "config-absent"
        p1, out1 = self.run_cmd(env={"AGENTKIT_CONFIG": str(absent)})
        self.assertEqual((p1.returncode, p1.stderr, out1), (0, "", ref))
        self.assertNotIn(str(absent), p1.stdout + p1.stderr)
        file = self.tmp / "config-file"
        file.write_text("not a folder", encoding="utf-8")
        p2, out2 = self.run_cmd(env={"AGENTKIT_CONFIG": str(file)})
        self.assertEqual((p2.returncode, p2.stderr, out2), (0, "", ref))
        self.assertNotIn(str(file), p2.stdout + p2.stderr)

    def test_unreadable_dir_or_file_is_silently_ignored(self):
        _, ref = self.run_cmd()
        rule = self.write_private("rules/a.md", "# common/a.md\nPRIVATE_A\n")
        env = {"AGENTKIT_CONFIG": str(self.config)}
        for path, permissions in ((rule, 0o644), (rule.parent, 0o755), (self.config, 0o755)):
            path.chmod(0)
            try:
                p, out = self.run_cmd(env=env)
            finally:
                path.chmod(permissions)
            self.assertEqual((p.returncode, p.stderr, out), (0, "", ref), path)

    def test_default_dir_is_in_home_config_agentkit(self):
        default = self.home / ".config" / "agentkit" / "rules"
        default.mkdir(parents=True)
        (default / "a.md").write_text("# common/a.md\nPRIVATE_DEFAULT\n", encoding="utf-8")
        p, out = self.run_cmd()
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("PRIVATE_DEFAULT", out)
        self.assertNotIn("PUBLIC_COMMON_A", out)

    def test_private_rule_replaces_common_and_adds_new_name(self):
        self.write_private("rules/a.md", "# common/a.md\nPRIVATE_A\n")
        self.write_private("rules/z.md", "# common/z.md\nPRIVATE_Z\n")
        p, out = self.run_cmd(env={"AGENTKIT_CONFIG": str(self.config)})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("PRIVATE_A", out)
        self.assertNotIn("PUBLIC_COMMON_A", out)
        self.assertIn("## Rules: common/z.md", out)
        self.assertIn("PRIVATE_Z", out)
        self.assertEqual(out.count("## Rules: common/a.md"), 1)

    def test_private_personal_rule_added_in_personal_only(self):
        self.write_private("rules/a.md", "# common/a.md\nPRIVATE_A\n")
        self.write_private("rules/personal/extra.md", "# personal/extra.md\nPERSONAL_PRIVATE\n")
        env = {"AGENTKIT_CONFIG": str(self.config)}
        p, out = self.run_cmd(env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("PERSONAL_PRIVATE", out)
        self.assertIn("## Rules: personal/extra.md", out)
        work = self.home / "job" / "x"
        work.mkdir(parents=True)
        p2, out2 = self.run_cmd(cwd=work, env=env)
        self.assertEqual(p2.returncode, 0, p2.stderr)
        self.assertTrue(out2.startswith("Context: work ("))
        self.assertIn("PRIVATE_A", out2)
        self.assertNotIn("PERSONAL_PRIVATE", out2)
        self.assertNotIn("personal/extra.md", out2)

    def test_personal_private_rule_ignored_when_personal_plugin_on(self):
        self.write_private("rules/personal/extra.md", "# personal/extra.md\nPERSONAL_PRIVATE\n")
        env = {"AGENTKIT_CONFIG": str(self.config)}
        claude = self.home / ".claude"
        claude.mkdir()
        settings = claude / "settings.json"
        settings.write_text(json.dumps({"enabledPlugins": {user_config.PERSONAL_PLUGIN: True}}), encoding="utf-8")
        p, out = self.run_cmd(env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("PERSONAL_PRIVATE", out)
        other = self.tmp / "config claude"
        other.mkdir()
        (other / "settings.json").write_text('{"enabledPlugins": {}}', encoding="utf-8")
        p2, out2 = self.run_cmd(env=dict(env, CLAUDE_CONFIG_DIR=str(other)))
        self.assertIn("PERSONAL_PRIVATE", out2, p2.stderr)
        settings.write_text(json.dumps({"enabledPlugins": {user_config.PERSONAL_PLUGIN: False}}), encoding="utf-8")
        p3, out3 = self.run_cmd(env=env)
        self.assertIn("PERSONAL_PRIVATE", out3, p3.stderr)

    def test_private_channel_rule_replaces_channel_rule(self):
        self.write_private("rules/channel/orca.md", "# channel/orca\nPRIVATE_CHANNEL_ORCA\n")
        env = {"AGENTKIT_CONFIG": str(self.config), "ORCA_TERMINAL_HANDLE": "h"}
        p, out = self.run_cmd(env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("PRIVATE_CHANNEL_ORCA", out)
        self.assertNotIn("PUBLIC_CHANNEL_ORCA", out)
        self.assertEqual(out.count("## Rules: channel/orca.md"), 1)
        p2, out2 = self.run_cmd(env={"AGENTKIT_CONFIG": str(self.config), "TERM_PROGRAM": "iTerm.app"})
        self.assertIn("PUBLIC_CHANNEL_TERMINAL", out2)
        self.assertNotIn("PRIVATE_CHANNEL_ORCA", out2)

    def test_private_channel_rule_without_public_rule_is_injected(self):
        (self.plugin / "rules" / "channel" / "orca.md").unlink()
        self.write_private("rules/channel/orca.md", "# channel/orca\nPRIVATE_CHANNEL_ORCA\n")
        p, out = self.run_cmd(env={"AGENTKIT_CONFIG": str(self.config), "ORCA_TERMINAL_HANDLE": "h"})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(out.count("## Rules: channel/orca.md"), 1)
        self.assertIn("PRIVATE_CHANNEL_ORCA", out)

    def test_on_demand_private_rule_indexed_without_body(self):
        path = self.write_private(
            "rules/d.md", '---\non-demand: "Before cleaning up a worktree"\n---\n# Detail\nPRIVATE_BODY\n')
        p, out = self.run_cmd(env={"AGENTKIT_CONFIG": str(self.config)})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("PRIVATE_BODY", out)
        self.assertNotIn("## Rules: common/d.md", out)
        lines = [l for l in out.splitlines() if "Before cleaning up a worktree" in l]
        self.assertEqual(len(lines), 1, out)
        self.assertIn(str(path), lines[0])

    def test_private_work_context_adds_dirs(self):
        self.write_private("work-dirs.txt", "# private\n~/private-work\n")
        folder = self.home / "private-work" / "under"
        folder.mkdir(parents=True)
        p, out = self.run_cmd(cwd=folder, env={"AGENTKIT_CONFIG": str(self.config)})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(out.startswith("Context: work ("), out[:80])
        self.assertIn("private-work", out.splitlines()[0])
        public = self.home / "job"
        public.mkdir()
        p2, out2 = self.run_cmd(cwd=public, env={"AGENTKIT_CONFIG": str(self.config)})
        self.assertTrue(out2.startswith("Context: work ("), out2[:80])

    def test_private_work_host_detects_repo(self):
        if not GIT:
            self.fail("git not found")
        self.write_private("work-hosts", "# work host\ngitlab.private.test\n")
        d = self.repo("r", "https://gitlab.private.test/softwares/products/uem")
        p, out = self.run_cmd(cwd=d, env={"AGENTKIT_CONFIG": str(self.config)})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertTrue(out.startswith("Context: work ("), out[:80])
        self.assertIn("gitlab.private.test", out.splitlines()[0])

    def test_private_work_host_with_bom(self):
        self.write_private("work-hosts", "\ufeffgitlab.private.test\n")
        d = self.repo("bom", "https://gitlab.private.test/a/b")
        _, out = self.run_cmd(cwd=d, env={"AGENTKIT_CONFIG": str(self.config)})
        self.assertTrue(out.startswith("Context: work ("), out[:80])

    def test_private_rules_as_a_file_are_ignored(self):
        config = self.tmp / "config-rules-file"
        config.mkdir()
        (config / "rules").write_text("not a folder", encoding="utf-8")
        p, out = self.run_cmd(env={"AGENTKIT_CONFIG": str(config)})
        p0, ref = self.run_cmd()
        self.assertEqual((p.returncode, p.stderr, out), (0, "", ref))


if __name__ == "__main__":
    unittest.main()
