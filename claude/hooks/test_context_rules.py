"""Tests of hooks/context.py: work/personal detection, splitting rules into chunks,
log, fail-open. Stdlib unittest; everything in temporary folders."""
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
PLUGIN = SCRIPT.parent.parent
os.environ["AGENTKIT_WORK_HOSTS"] = "gitlab.example.test"   # the host of the "work" context comes from the environment
os.environ["AGENTKIT_CONFIG"] = "/nonexistent-agentkit-config-tests"   # no private folder inherited from the workstation
os.environ.pop("CLAUDE_CONFIG_DIR", None)
spec = importlib.util.spec_from_file_location("agentkit_context", SCRIPT)
context = importlib.util.module_from_spec(spec)
spec.loader.exec_module(context)

GIT = shutil.which("git")


def git(folder, *args):
    subprocess.run([GIT, "-C", str(folder)] + list(args), check=True, capture_output=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.home = self.tmp / "home"
        self.home.mkdir()
        # mini plugin: the copied script, known rules, a list of work folders
        self.plugin = self.tmp / "plugin"
        (self.plugin / "hooks").mkdir(parents=True)
        for name in ("context.py", "user_config.py"):
            if Path(__file__).with_name(name).is_file():
                shutil.copy(str(Path(__file__).with_name(name)), str(self.plugin / "hooks" / name))
        for ctx, names in (("common", ("a.md", "b.md")), ("personal", ("p.md",)), ("work", ("w.md",))):
            (self.plugin / "rules" / ctx).mkdir(parents=True)
            for n in names:
                (self.plugin / "rules" / ctx / n).write_text("# %s/%s\nline one\nline two\n" % (ctx, n), encoding="utf-8")
        (self.plugin / "rules" / "channel").mkdir()
        for c in ("orca", "t3", "terminal"):
            (self.plugin / "rules" / "channel" / ("%s.md" % c)).write_text("# channel/%s\nchannel rule\n" % c, encoding="utf-8")
        (self.plugin / "work-dirs.txt").write_text("# work folders\n~/job\n", encoding="utf-8")

    def repo(self, name, remote=None):
        d = self.tmp / name
        d.mkdir(parents=True, exist_ok=True)
        git(d, "init", "-q")
        if remote:
            git(d, "remote", "add", "origin", remote)
        return d

    def run_cmd(self, chunk, payload, plugin=None, cwd=None, env=None, args=()):
        # controlled environment: no IDE variable inherited from the workstation running the tests
        base = {k: v for k, v in os.environ.items()
                if not (k.startswith(("ORCA_", "T3CODE_")) or k in ("CLAUDE_CODE_ENTRYPOINT", "TERM_PROGRAM"))}
        env = dict(base, HOME=str(self.home), **(env or {}))
        p = subprocess.run([sys.executable, str((plugin or self.plugin) / "hooks" / "context.py"), "--chunk", str(chunk)] + list(args),
                           input=payload if isinstance(payload, str) else json.dumps(payload),
                           capture_output=True, text=True, env=env, cwd=str(cwd or self.tmp))
        output = json.loads(p.stdout)["hookSpecificOutput"] if p.stdout.strip() else None
        return p, output


class TestDetection(Base):
    def detect(self, cwd):
        return context.detect(str(cwd), self.plugin, home=str(self.home))

    def test_example_remote_https_and_ssh(self):
        for url in ("https://gitlab.example.test/softwares/products/uem", "git@gitlab.example.test:dev/robot-framework.git"):
            d = self.repo("r%d" % len(url), url)
            ctx, pattern = self.detect(d)
            self.assertEqual(ctx, "work", url)
            self.assertIn("gitlab.example.test", pattern)

    def test_example_remote_from_a_subdir(self):
        d = self.repo("r", "https://gitlab.example.test/x/y")
        (d / "src" / "a").mkdir(parents=True)
        self.assertEqual(self.detect(d / "src" / "a")[0], "work")

    def test_github_remote_is_personal(self):
        d = self.repo("g", "https://github.com/example/x.git")
        self.assertEqual(self.detect(d)[0], "personal")

    def test_host_resembling_example_is_personal(self):
        d = self.repo("l", "https://gitlab.example.test.example.com/x/y")
        self.assertEqual(self.detect(d)[0], "personal")

    def test_repo_without_remote_is_personal(self):
        self.assertEqual(self.detect(self.repo("n"))[0], "personal")

    def test_known_dir_and_its_subdirs_are_work(self):
        known = self.home / "job"
        (known / "project" / "src").mkdir(parents=True)
        for d in (known, known / "project" / "src"):
            ctx, pattern = self.detect(d)
            self.assertEqual(ctx, "work")
            self.assertIn("job", pattern)

    def test_sibling_of_known_dir_is_personal(self):
        other = self.home / "job-personal"
        other.mkdir()
        self.assertEqual(self.detect(other)[0], "personal")

    def test_unknown_dir_without_git_is_personal(self):
        self.assertEqual(self.detect(self.tmp)[0], "personal")

    def test_missing_list_is_empty(self):
        (self.plugin / "work-dirs.txt").unlink()
        self.assertEqual(self.detect(self.tmp)[0], "personal")


class TestChannel(Base):
    CASES = (({"ORCA_TERMINAL_HANDLE": "h"}, "orca"),
           ({"ORCA_CLI_COMMAND": "/x/orca"}, "orca"),
           ({"TERM_PROGRAM": "Orca"}, "orca"),
           ({"TERM_PROGRAM": "iTerm.app", "ORCA_TERMINAL_HANDLE": ""}, "terminal"),
           ({}, "terminal"),
           ({"T3CODE_THREAD_ID": "th"}, "t3"),
           ({"CLAUDE_CODE_ENTRYPOINT": "t3-code", "ORCA_CLI_COMMAND": "/x/orca"}, "t3"))

    def payload(self, **extra):
        return dict({"hook_event_name": "SessionStart", "session_id": "s1", "cwd": str(self.tmp)}, **extra)

    def test_channel_detection(self):
        for env, expected in self.CASES:
            self.assertEqual(context.detect_channel(env)[0], expected, env)

    def test_only_channel_rule_injected_after_common_and_personal(self):
        for env, channel in self.CASES:
            p, out = self.run_cmd(0, self.payload(), env=env)
            text = out["additionalContext"]
            self.assertTrue(text.startswith("Context: personal ("), text[:60])
            self.assertIn(" \u00b7 channel %s \u00b7 part 01/01\n" % channel, text.splitlines()[0] + "\n")
            self.assertIn("# channel/%s\n" % channel, text, env)
            for other in {"orca", "t3", "terminal"} - {channel}:
                self.assertNotIn("# channel/%s\n" % other, text, env)
            self.assertLess(text.index("# personal/p.md"), text.index("## Rules: channel/%s.md" % channel))

    def test_personal_only_injects_no_channel(self):
        p, out = self.run_cmd(0, self.payload(), env={"ORCA_CLI_COMMAND": "/x/orca"}, args=("--personal-only",))
        self.assertIn("# personal/p.md", out["additionalContext"])
        self.assertNotIn("# channel/", out["additionalContext"])
        self.assertNotIn("# common/", out["additionalContext"])

    def test_log_records_the_channel(self):
        self.run_cmd(0, self.payload(), env={"ORCA_CLI_COMMAND": "/x/orca"})
        e = json.loads((self.home / ".local/state/agentkit/context.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(e["channel"], "orca")

    def test_missing_channel_rule_breaks_nothing(self):
        (self.plugin / "rules" / "channel" / "orca.md").unlink()
        p, out = self.run_cmd(0, self.payload(), env={"ORCA_CLI_COMMAND": "/x/orca"})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("channel orca", out["additionalContext"])
        self.assertIn("# common/a.md", out["additionalContext"])

    def test_channel_dir_is_not_a_context(self):
        names = [n for n, _ in context.rules(self.plugin, ("common", "personal"))]
        self.assertFalse(any(n.startswith("channel/") for n in names))


class TestPluginRoot(unittest.TestCase):
    def test_variable_is_replaced_by_root(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "rules" / "common").mkdir(parents=True)
            (Path(d) / "rules" / "common" / "a.md").write_text("Run ${CLAUDE_PLUGIN_ROOT}/scripts/x.sh\n", encoding="utf-8")
            (name, text), = context.rules(d, ("common",))
            self.assertEqual(text, "Run %s/scripts/x.sh\n" % d)

    def test_no_plugin_rule_keeps_a_variable_after_injection(self):
        for name, text in context.rules(PLUGIN, ("common",)):
            self.assertNotIn("${CLAUDE_PLUGIN_ROOT}", text, name)


class TestSplit(unittest.TestCase):
    def files(self):
        return [("common/a.md", "# A\n" + "x" * 40 + "\n" + "y" * 40 + "\n"),
                ("common/b.md", "# B\n" + "".join("line %02d..............\n" % i for i in range(30)))]

    def test_deterministic_and_bounded(self):
        m1 = context.split(self.files(), "Context: personal (t)\n", limit=200)
        m2 = context.split(self.files(), "Context: personal (t)\n", limit=200)
        self.assertEqual(m1, m2)
        self.assertGreater(len(m1), 3)
        self.assertTrue(all(0 < len(m) <= 200 for m in m1), [len(m) for m in m1])
        self.assertTrue(all(m.startswith("Context: personal (t)\n") for m in m1))

    def test_splits_on_line_ends_and_loses_nothing(self):
        chunks = context.split(self.files(), "", limit=200)
        for m in chunks:
            self.assertTrue(m.endswith("\n"))
        # recover each file by removing the headers: identical bytes
        rebuilt = {}
        for m in chunks:
            name, after_header = None, False
            for line in m.splitlines(True):
                if line.startswith("## Rules: "):
                    name = line[len("## Rules: "):].strip().replace(" (continued)", "")
                    rebuilt.setdefault(name, "")
                    after_header = True
                elif after_header:
                    after_header = False  # empty line that follows the header
                elif name:
                    rebuilt[name] += line
        for name, text in self.files():
            self.assertEqual(rebuilt[name].strip("\n"), text.strip("\n"), name)

    def test_file_header_comes_first_and_continuation_is_marked(self):
        chunks = context.split(self.files(), "", limit=200)
        self.assertTrue(chunks[0].startswith("## Rules: common/a.md\n"))
        self.assertTrue(any("## Rules: common/b.md (continued)" in m for m in chunks[1:]))

    def test_line_longer_than_limit_is_cut(self):
        chunks = context.split([("common/z.md", "z" * 1000 + "\n")], "", limit=300)
        self.assertTrue(all(len(m) <= 300 for m in chunks))
        body = [l for m in chunks for l in m.splitlines() if not l.startswith("## ")]
        self.assertEqual("".join(body).count("z"), 1000)


class TestNumbering(unittest.TestCase):
    def test_each_chunk_starts_with_context_line_and_rank(self):
        files = [("common/a.md", "".join("line %03d................\n" % i for i in range(900)))]
        chunks = context.number_lines(files, "Context: personal (t)")
        n = len(chunks)
        self.assertGreater(n, 1)
        for i, m in enumerate(chunks, 1):
            self.assertTrue(m.startswith("Context: personal (t) \u00b7 part %02d/%02d\n" % (i, n)), m[:60])

    def test_no_file_no_chunk(self):
        self.assertEqual(context.number_lines([], "Context: personal (t)"), [])


class TestRules(Base):
    def test_stable_order_common_then_context(self):
        names = [n for n, _ in context.rules(self.plugin, ("common", "personal"))]
        self.assertEqual(names, ["common/a.md", "common/b.md", "personal/p.md"])

    def test_rule_with_paths_is_not_injected(self):
        (self.plugin / "rules" / "common" / "py.md").write_text('---\npaths:\n  - "**/*.py"\n---\n# py\n', encoding="utf-8")
        names = [n for n, _ in context.rules(self.plugin, ("common",))]
        self.assertNotIn("common/py.md", names)

    def test_subdir_is_ignored(self):
        (self.plugin / "rules" / "work" / "python").mkdir()
        (self.plugin / "rules" / "work" / "python" / "x.md").write_text("x\n", encoding="utf-8")
        self.assertEqual([n for n, _ in context.rules(self.plugin, ("work",))], ["work/w.md"])


class TestSessionStart(Base):
    def payload(self, cwd, **extra):
        return dict({"hook_event_name": "SessionStart", "session_id": "s1", "cwd": str(cwd), "source": "startup"}, **extra)

    def test_chunk_0_starts_with_context_line(self):
        p, out = self.run_cmd(0, self.payload(self.tmp))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(out["hookEventName"], "SessionStart")
        self.assertTrue(out["additionalContext"].startswith("Context: personal ("), out["additionalContext"][:80])
        self.assertIn("# common/a.md", out["additionalContext"])
        self.assertIn("# personal/p.md", out["additionalContext"])
        self.assertNotIn("# work/w.md", out["additionalContext"])

    def test_work_detected_from_known_dir(self):
        d = self.home / "job" / "x"
        d.mkdir(parents=True)
        p, out = self.run_cmd(0, self.payload(d))
        self.assertTrue(out["additionalContext"].startswith("Context: work ("))
        self.assertIn("# common/a.md", out["additionalContext"])
        self.assertNotIn("# work/w.md", out["additionalContext"])  # no more work rules in agentkit
        self.assertNotIn("# personal/p.md", out["additionalContext"])

    def test_empty_chunk_outputs_nothing(self):
        p, out = self.run_cmd(9, self.payload(self.tmp))
        self.assertEqual((p.returncode, p.stdout, out), (0, "", None))

    def test_log_has_one_line_per_detection(self):
        self.run_cmd(0, self.payload(self.tmp))
        self.run_cmd(1, self.payload(self.tmp))  # the other chunks do not log
        lines = (self.home / ".local/state/agentkit/context.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        e = json.loads(lines[0])
        self.assertEqual((e["context"], e["session"], e["event"]), ("personal", "s1", "SessionStart"))
        self.assertTrue(e["reason"] and e["ts"])

    def test_empty_or_invalid_json_input_does_not_crash(self):
        for payload in ("", "not json", "{}"):
            p, out = self.run_cmd(0, payload)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(out["additionalContext"].startswith("Context: personal ("))

    def test_internal_error_common_only_exit_0_one_stderr_line(self):
        (self.plugin / "work-dirs.txt").unlink()
        (self.plugin / "work-dirs.txt").mkdir()  # unreadable: detection error
        p, out = self.run_cmd(0, self.payload(self.tmp))
        self.assertEqual(p.returncode, 0)
        self.assertEqual(len(p.stderr.strip().splitlines()), 1, p.stderr)
        self.assertIn("# common/a.md", out["additionalContext"])
        self.assertNotIn("# personal/p.md", out["additionalContext"])
        self.assertTrue(out["additionalContext"].startswith("Context: common only"))

    def test_ticket_in_message_injects_nothing(self):
        p, out = self.run_cmd(0, {"hook_event_name": "UserPromptSubmit", "session_id": "s2", "cwd": str(self.tmp),
                                 "prompt": "look at TICKET-1234"})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("# work/w.md", (out or {}).get("additionalContext", ""))


class TestRealPluginRules(unittest.TestCase):
    """Neutral rules in common/, specific ones in channel/: what each channel really receives at startup."""

    def startup_context(self, env_channel):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(tmp), True)
        base = {k: v for k, v in os.environ.items()
                if not (k.startswith(("ORCA_", "T3CODE_")) or k in ("CLAUDE_CODE_ENTRYPOINT", "TERM_PROGRAM"))}
        env = dict(base, HOME=str(tmp), **env_channel)
        payload = json.dumps({"hook_event_name": "SessionStart", "session_id": "s1", "cwd": str(tmp)})
        chunks = []
        for i in range(context.SESSION_START_COUNT):
            p = subprocess.run([sys.executable, str(SCRIPT), "--chunk", str(i)], input=payload,
                               capture_output=True, text=True, env=env, cwd=str(tmp))
            self.assertEqual(p.returncode, 0, p.stderr)
            if p.stdout.strip():
                chunks.append(json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"])
        # the plugin path (expanded variable) may contain "orca" depending on where the checkout is: irrelevant here
        return "\n".join(chunks).replace(str(PLUGIN), "<plugin>")

    def test_no_common_rule_names_orca(self):
        for path in sorted((PLUGIN / "rules" / "common").glob("*.md")):
            self.assertNotIn("orca", path.read_text(encoding="utf-8").lower(), path.name)

    def test_startup_under_orca(self):
        text = self.startup_context({"ORCA_CLI_COMMAND": "/x/orca"})
        self.assertIn("channel orca", text)   # header only: the rule comes from the private folder (test_user_config.py)
        self.assertNotIn("## Rules: channel/", text)

    def test_startup_under_t3(self):
        text = self.startup_context({"T3CODE_THREAD_ID": "th"})
        self.assertIn("channel t3", text)
        self.assertIn("## Rules: channel/t3.md", text)
        self.assertNotIn("## Rules: channel/terminal.md", text)
        self.assertIn("t3_worktree_handoff", text)

    def test_headless_session_is_announced(self):
        self.assertIn("channel terminal · headless", self.startup_context({"CLAUDE_CODE_ENTRYPOINT": "sdk-cli"}))
        self.assertNotIn("headless\n\n", self.startup_context({"CLAUDE_CODE_ENTRYPOINT": "cli"}))

    def test_channel_rules_are_short(self):
        for path in (PLUGIN / "rules" / "channel").glob("*.md"):
            self.assertLessEqual(len(path.read_text(encoding="utf-8")), 3000, path.name)


class TestCapacity(unittest.TestCase):
    """The plugin's real rules fit in the chunks planned by hooks.json."""

    def chunks(self, contexts, line):
        return context.number_lines(context.rules(PLUGIN, contexts), line)

    def test_common_plus_personal_fits_in_session_start_chunks(self):
        m = self.chunks(("common", "personal"), "Context: personal (reason)")
        self.assertLessEqual(len(m), context.SESSION_START_COUNT, "%d chunks, %d characters" % (len(m), sum(map(len, m))))
        self.assertTrue(all(len(x) <= context.LIMIT for x in m))

    def test_common_personal_and_channel_fit_in_chunks(self):
        for c in ("orca", "terminal"):
            files = context.rules(PLUGIN, ("common", "personal")) + context.channel_rule(PLUGIN, c)
            m = context.number_lines(files, "Context: personal (reason) \u00b7 channel %s" % c)
            self.assertLessEqual(len(m), context.SESSION_START_COUNT, c)
            self.assertTrue(all(len(x) <= context.LIMIT for x in m), c)

    def test_common_alone_fits_in_session_start_chunks(self):
        m = self.chunks(("common",), "Context: work (reason)")
        self.assertLessEqual(len(m), context.SESSION_START_COUNT)
        self.assertTrue(all(len(x) <= context.LIMIT for x in m))

    def test_no_chunk_exceeds_9500_characters(self):
        self.assertEqual(context.LIMIT, 9500)
        for ctx in (("common", "personal"), ("common",)):
            for m in self.chunks(ctx, "Context: x (y)"):
                self.assertLessEqual(len(m), 9500)

    def test_hooks_json_declares_as_many_chunks_as_capacity(self):
        hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]

        def indices(event):
            return sorted(int(e["command"].rsplit("--chunk ", 1)[1]) for g in hooks[event] for e in g["hooks"]
                          if "context.py" in e["command"])
        self.assertEqual(indices("SessionStart"), list(range(context.SESSION_START_COUNT)))
        self.assertEqual(indices("UserPromptSubmit"), [])
        self.assertEqual(context.SESSION_START_COUNT, 10)

    def test_public_rules_plus_18_000_private_chars_fit_capacity(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(tmp), True)
        config = tmp / "config"
        (config / "rules").mkdir(parents=True)
        text = "# common/big.md\n"
        i = 0
        while len(text) < 18000:
            text += "private line %04d ................................................\n" % i
            i += 1
        (config / "rules" / "big.md").write_text(text, encoding="utf-8")
        env, home = {}, str(tmp)
        files = (context.rules(PLUGIN, ("common", "personal"), private_folder=config, env=env, home=home)
                    + context.channel_rule(PLUGIN, "orca", private_folder=config, env=env, home=home)
                    + context.on_demand_index(
                        context.on_demand_rules(PLUGIN, ("common", "personal"), private_folder=config,
                                                     env=env, home=home), PLUGIN))
        chunks = context.number_lines(files, "Context: personal (reason) \u00b7 channel orca")
        total = sum(len(m) for m in chunks)
        self.assertGreaterEqual(total, 30000, "%d characters" % total)
        self.assertLessEqual(len(chunks), context.SESSION_START_COUNT, "%d chunks" % len(chunks))
        self.assertTrue(all(len(m) <= context.LIMIT for m in chunks), [len(m) for m in chunks])


class TestOnDemand(Base):
    """`on-demand:` rule = one index line at startup, not its text; `if-path:` = only if the path exists."""

    def write(self, name, header, body="# Detail\nSECRET_RULE_BODY\n"):
        (self.plugin / "rules" / "common" / name).write_text("---\n%s\n---\n%s" % (header, body), encoding="utf-8")

    def start(self, *args):
        env = {k: v for k, v in os.environ.items()
               if not (k.startswith(("ORCA_", "T3CODE_")) or k in ("CLAUDE_CODE_ENTRYPOINT", "TERM_PROGRAM"))}
        env["HOME"] = str(self.home)
        payload = json.dumps({"hook_event_name": "SessionStart", "session_id": "s1", "cwd": str(self.tmp)})
        p = subprocess.run([sys.executable, str(self.plugin / "hooks" / "context.py"), "--all"] + list(args),
                           input=payload, capture_output=True, text=True, env=env, cwd=str(self.tmp))
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_on_demand_rule_injects_only_its_index_line(self):
        self.write("d.md", 'on-demand: "Before cleaning up a worktree"')
        text = self.start()
        self.assertNotIn("SECRET_RULE_BODY", text)
        self.assertNotIn("## Rules: common/d.md", text)
        lines = [l for l in text.splitlines() if "Before cleaning up a worktree" in l]
        self.assertEqual(len(lines), 1, text)
        self.assertIn(str((self.plugin / "rules" / "common" / "d.md").resolve()), lines[0])

    def test_index_path_exists(self):
        self.write("d.md", "on-demand: Before cleaning up")
        entries = context.on_demand_rules(self.plugin, ("common",))
        self.assertEqual([n for n, _, _ in entries], ["common/d.md"])
        for _, _, path in entries:
            self.assertTrue(os.path.isabs(path) and os.path.isfile(path), path)

    def test_other_rules_stay_whole_and_no_index_without_on_demand(self):
        text = self.start()
        self.assertIn("# common/a.md", text)
        self.assertNotIn("read on demand", text)

    def test_on_demand_rule_leaves_rules(self):
        self.write("d.md", "on-demand: Before cleaning up")
        self.assertNotIn("common/d.md", [n for n, _ in context.rules(self.plugin, ("common",))])

    def test_if_path_missing_rule_is_injected_nowhere(self):
        absent = self.tmp / "nas-absent"
        self.write("n.md", "if-path: %s" % absent)
        self.write("m.md", "on-demand: When\nif-path: %s" % absent)
        text = self.start()
        self.assertNotIn("SECRET_RULE_BODY", text)
        self.assertNotIn("m.md", text)

    def test_on_demand_rule_without_trigger_stays_fully_injected(self):
        self.write("v.md", "on-demand:")
        self.assertIn("SECRET_RULE_BODY", self.start())

    def test_index_gives_plugin_root_for_rule_paths(self):
        self.write("d.md", "on-demand: Before cleaning up")
        self.assertIn("`${CLAUDE_PLUGIN_ROOT}` there is %s." % self.plugin.resolve(), self.start())

    def test_rule_is_injected_if_path_exists(self):
        (self.tmp / "nas-present").mkdir()
        self.write("n.md", "if-path: %s" % (self.tmp / "nas-present"))
        self.assertIn("SECRET_RULE_BODY", self.start())


class TestLightStartup(unittest.TestCase):
    """The plugin's real rules: the essentials in full, the rest as one index line to a file that exists."""
    ON_DEMAND = {"common/agent-return.md", "common/waiting.md", "common/task-list-details.md",
                    "common/browser.md", "common/repo-recon.md", "common/shell.md",
                    "common/tests.md", "common/worktree-cleanup.md"}
    CACHE_ROOT = 70   # ~/.claude/plugins/cache/<plugin>/<plugin>/<12 hex>
    BUDGET = 13500   # characters injected by this plugin (common); with the private folder, 30,000 at most

    def startup_context(self, channel_env):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(tmp), True)
        base = {k: v for k, v in os.environ.items()
                if not (k.startswith(("ORCA_", "T3CODE_")) or k in ("CLAUDE_CODE_ENTRYPOINT", "TERM_PROGRAM"))}
        p = subprocess.run([sys.executable, str(SCRIPT), "--all"], capture_output=True, text=True, cwd=str(tmp),
                           input=json.dumps({"session_id": "s1", "cwd": str(tmp)}), env=dict(base, HOME=str(tmp), **channel_env))
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_on_demand_rules_are_the_expected_ones(self):
        names = {n for n, _, _ in context.on_demand_rules(PLUGIN, ("common",))}
        self.assertEqual(names, self.ON_DEMAND)

    def test_each_on_demand_rule_is_one_index_line_to_an_existing_file(self):
        text = self.startup_context({"ORCA_TERMINAL_HANDLE": "h"})
        for name, when, path in context.on_demand_rules(PLUGIN, ("common",)):
            self.assertTrue(os.path.isabs(path) and os.path.isfile(path), path)
            self.assertEqual(text.count(path), 1, name)
            self.assertIn("- %s: %s\n" % (path, when), text)
            last = [l for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()][-1]
            self.assertNotIn(last, text, "the text of %s is injected in full" % name)
            self.assertNotIn("## Rules: %s" % name, text)

    def test_index_is_short(self):
        text = self.startup_context({"ORCA_TERMINAL_HANDLE": "h"})
        index = text[text.index("## Rules: read on demand"):]
        self.assertLessEqual(len(index), 400 * len(self.ON_DEMAND))

    def test_startup_budget_under_orca(self):
        text = self.startup_context({"ORCA_TERMINAL_HANDLE": "h"})
        # the plugin path changes with where the checkout is: bring it back to that of the real cache (%d characters)
        text = text.replace(str(PLUGIN), "x" * self.CACHE_ROOT)
        self.assertLessEqual(len(text), self.BUDGET, "%d characters injected" % len(text))



if __name__ == "__main__":
    unittest.main()
