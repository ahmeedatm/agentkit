"""Tests of bin/ide: fake CLIs (ORCA_CLI_COMMAND), temporary git repository and HOME."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

BIN = Path(__file__).resolve().parent
IDE = BIN / "ide"
HOOKS = BIN.parent / "hooks"

IDE_VARS = ("CLAUDE_CODE_ENTRYPOINT", "TERM_PROGRAM")


def load_module(path, name):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def fake_cli(tmp_path, name, code=0, fail_on=(), empty_list=False):
    """Fake CLI: writes its argv (repr) to <name>.log, one line per call.

    code: exit code of the `agent launch` calls (the others return 0); fail_on: subcommands that return 1
    (e.g. ("repo set",)); `worktree list` returns as JSON the folders of HOME/orca/workspaces/*/* (empty if empty_list).
    """
    log = tmp_path / (name + ".log")
    script = tmp_path / name
    script.write_text(
        "#!/usr/bin/env python3\nimport glob, json, os, sys\n"
        "open(%r, 'a').write(repr(sys.argv[1:]) + '\\n')\n"
        "sub = ' '.join(sys.argv[1:3])\n"
        "if sub == 'worktree list':\n"
        "    paths = [] if %r else sorted(glob.glob(os.path.expanduser('~/orca/workspaces/*/*')))\n"
        "    print(json.dumps({'result': {'worktrees': [{'path': c} for c in paths]}}))\n"
        "    sys.exit(0)\n"
        "print('output-%s')\n"
        "sys.exit(1 if sub in %r else (%d if sub == 'agent launch' else 0))\n"
        % (str(log), empty_list, name, tuple(fail_on), code))
    script.chmod(0o755)
    return script, log


def calls(log):
    return [eval(line) for line in log.read_text().splitlines()] if log.exists() else []


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "home"
    h.mkdir()
    return h


@pytest.fixture
def repo(tmp_path):
    d = tmp_path / "my-repo"
    d.mkdir()
    g = lambda *a: subprocess.run(["git", "-C", str(d)] + list(a), check=True, capture_output=True)
    g("init", "-q", "-b", "main")
    g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "init")
    return d


def ide(args, home, env_extra=None, stdin=None, cwd=None):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("ORCA_", "T3CODE_")) and k not in IDE_VARS}
    env["HOME"] = str(home)
    env.update(env_extra or {})
    return subprocess.run([sys.executable, str(IDE)] + args, capture_output=True, text=True,
                          env=env, input=stdin, cwd=cwd)


# --- channel ---

@pytest.mark.parametrize("env,expected", [
    ({}, "terminal"),
    ({"ORCA_TERMINAL_HANDLE": "x"}, "orca"),
    ({"TERM_PROGRAM": "Orca"}, "orca"),
    ({"ORCA_CLI_COMMAND": ""}, "terminal"),
])
def test_channel(home, env, expected):
    r = ide(["channel"], home, env)
    assert (r.returncode, r.stdout.strip()) == (0, expected)


def test_verbose_channel_gives_reason(home):
    r = ide(["channel", "-v"], home, {"ORCA_TERMINAL_HANDLE": "x"})
    assert r.stdout.strip() == "orca (ORCA_TERMINAL_HANDLE)"


def test_detection_parity_with_context():
    ide_mod = load_module(IDE, "ide_mod")
    ctx = load_module(HOOKS / "context.py", "context_mod")
    branch_mod = load_branch()
    envs = [{}, {"ORCA_X": "1"}, {"ORCA_X": ""}, {"TERM_PROGRAM": "Orca"}, {"TERM_PROGRAM": "iTerm"},
            {"CLAUDE_CODE_ENTRYPOINT": "cli"}, {"T3CODE_THREAD_ID": "th"}, {"T3CODE_THREAD_ID": ""},
            {"CLAUDE_CODE_ENTRYPOINT": "t3-code"}, {"T3CODE_THREAD_ID": "th", "ORCA_X": "1"},
            {"OTHER_CODE_ENTRYPOINT": "t3-code"}]
    for env in envs:
        assert ide_mod.detect_channel(env) == ctx.detect_channel(env), env
        assert branch_mod.channel(env) == ctx.detect_channel(env)[0], env


def load_branch():
    sys.path.insert(0, str(HOOKS))
    try:
        from jev import branch
    finally:
        sys.path.remove(str(HOOKS))
    return branch


# --- usage ---

@pytest.mark.parametrize("args", [[], ["unknown"], ["session"], ["open"], ["state"], ["clean"],
                                  ["state", "x", "--status", "anything"]])
def test_usage_error_exits_2(home, args):
    assert ide(args, home).returncode == 2


def test_session_without_brief_exits_2(home, repo):
    r = ide(["session", "--name", "a", "--repo", str(repo), "--channel", "terminal"], home)
    assert r.returncode == 2 and "brief" in r.stderr


# --- open ---

def test_open_orca(tmp_path, home):
    cli, log = fake_cli(tmp_path, "orca")
    r = ide(["open", "http://localhost:3000/a b"], home, {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 0
    assert calls(log) == [["tab", "create", "--url", "http://localhost:3000/a b", "--worktree", "active"]]


def test_open_terminal_dry_run(home):
    r = ide(["open", "http://x", "--dry-run"], home)
    assert r.returncode == 0 and r.stdout.split() in (["open", "http://x"], ["xdg-open", "http://x"])


# --- state ---

def test_orca_state_with_status(tmp_path, home):
    cli, log = fake_cli(tmp_path, "orca")
    r = ide(["state", "tests green", "--status", "in-review"], home, {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 0
    assert calls(log) == [["worktree", "set", "--worktree", "active", "--comment", "tests green",
                            "--workspace-status", "in-review", "--json"]]


def test_state_without_card_is_a_no_op(home):
    r = ide(["state", "in progress"], home)
    assert r.returncode == 0 and "no card under terminal" in r.stdout and "(in progress)" in r.stdout


# --- clean ---

def test_clean_delegates_to_script(tmp_path, home):
    r = ide(["clean", str(tmp_path / "wt"), "--dry-run"], home)
    expected = str(BIN.parent / "scripts" / "clean-worktree.sh")
    assert r.returncode == 0 and r.stdout.split() == [expected, str(tmp_path / "wt")]


def test_clean_delegates_to_script(tmp_path, home):
    r = ide(["clean", str(tmp_path / "wt"), "--dry-run"], home)
    expected = str(BIN.parent / "scripts" / "clean-worktree.sh")
    assert r.returncode == 0 and r.stdout.split() == [expected, str(tmp_path / "wt")]


def test_clean_propagates_script_exit_code(tmp_path, home):
    # the script rejects a folder that is not a worktree: its exit code is passed through
    d = tmp_path / "not-git"
    d.mkdir()
    r = ide(["clean", str(d)], home)
    assert r.returncode != 0 and r.returncode != 3


# --- session ---

BRIEF = 'Do "that" with $HOME and `date`; \'quote\' \\n end'


def expected_worktree(home, repo, name):
    return home / "orca" / "workspaces" / repo.name / name


def branch_of(path):
    return subprocess.run(["git", "-C", str(path), "symbolic-ref", "--short", "HEAD"], capture_output=True,
                          text=True).stdout.strip()


def test_session_orca(tmp_path, home, repo):
    cli, log = fake_cli(tmp_path, "orca")
    r = ide(["session", "--name", "Add Ça fast", "--repo", str(repo), "--agent", "codex", "--model", "m1",
             "--effort", "high", "--comment", "go", BRIEF], home, {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 0, r.stderr
    path = expected_worktree(home, repo, "add-ca-fast")
    assert path.is_dir() and branch_of(path) == "add-ca-fast"
    infos = json.loads(r.stdout.splitlines()[0])
    assert infos == {"channel": "orca", "path": str(path), "branch": "add-ca-fast"}
    assert "output-orca" in r.stdout
    visible, launch, card, listing = calls(log)
    assert visible == ["repo", "set", "--repo", "path:" + str(repo), "--external-worktree-visibility", "show",
                       "--json"]
    assert listing == ["worktree", "list", "--repo", "path:" + str(repo), "--limit", "500", "--json"]
    assert launch == ["agent", "launch", "--worktree", "path:" + str(path), "--agent", "codex", "--model", "m1",
                         "--effort", "high", "--prompt", BRIEF, "--json"]
    assert card == ["worktree", "set", "--worktree", "path:" + str(path), "--comment", "go", "--json"]


def test_orca_session_default_agent_and_unknown_card_without_failure(tmp_path, home, repo):
    # card: the CLI fails (host that does not know the worktree), the session still succeeds
    cli, log = fake_cli(tmp_path, "orca", fail_on=("worktree set",))
    r = ide(["session", "--name", "x", "--repo", str(repo), "--comment", "c", "b"], home,
            {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 0
    launch = [c for c in calls(log) if c[:2] == ["agent", "launch"]][0]
    assert launch[4:6] == ["--agent", "claude"]


def test_session_orca_cli_failure_propagates_exit_code(tmp_path, home, repo):
    cli, log = fake_cli(tmp_path, "orca", code=7)
    r = ide(["session", "--name", "x", "--repo", str(repo), "--comment", "c", "b"], home,
            {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 7 and [c[:2] for c in calls(log)] == [["repo", "set"], ["agent", "launch"]]


def test_orca_session_makes_repo_visible_before_launch(tmp_path, home, repo):
    cli, log = fake_cli(tmp_path, "orca")
    r = ide(["session", "--name", "v", "--repo", str(repo), "b"], home, {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 0
    order = [" ".join(c[:2]) for c in calls(log)]
    assert order == ["repo set", "agent launch", "worktree list"]


def test_orca_session_adds_unknown_repo_then_retries(tmp_path, home, repo):
    cli = tmp_path / "orca"
    log = tmp_path / "orca.log"
    mark = tmp_path / "added"
    cli.write_text("#!/usr/bin/env python3\nimport glob, json, os, sys\n"
                   "open(%r,'a').write(repr(sys.argv[1:])+'\\n')\n"
                   "sub=' '.join(sys.argv[1:3])\n"
                   "if sub=='repo add': open(%r,'w').write('x')\n"
                   "if sub=='repo set' and not os.path.exists(%r): sys.exit(1)\n"
                   "if sub=='worktree list':\n"
                   "    print(json.dumps({'result':{'worktrees':[{'path':c} for c in "
                   "glob.glob(os.path.expanduser('~/orca/workspaces/*/*'))]}}))\n"
                   % (str(log), str(mark), str(mark)))
    cli.chmod(0o755)
    r = ide(["session", "--name", "i", "--repo", str(repo), "b"], home, {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 0, r.stderr
    assert [" ".join(c[:2]) for c in calls(log)] == ["repo set", "repo add", "repo set", "agent launch",
                                                       "worktree list"]
    assert calls(log)[1] == ["repo", "add", "--path", str(repo), "--json"]


def test_orca_session_without_visibility_does_not_launch_agent(tmp_path, home, repo):
    cli, log = fake_cli(tmp_path, "orca", fail_on=("repo set", "repo add"))
    r = ide(["session", "--name", "n", "--repo", str(repo), "b"], home, {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 1 and "not made visible" in r.stderr
    assert not any(c[:2] == ["agent", "launch"] for c in calls(log))


def test_orca_session_worktree_missing_from_list_exits_4(tmp_path, home, repo):
    cli, log = fake_cli(tmp_path, "orca", empty_list=True)
    r = ide(["session", "--name", "z", "--repo", str(repo), "b"], home, {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 4
    assert str(expected_worktree(home, repo, "z")) in r.stderr and "missing" in r.stderr


def test_terminal_session_creates_worktree_and_exits_3(home, repo):
    r = ide(["session", "--name", "t", "--repo", str(repo), "b"], home)
    path = expected_worktree(home, repo, "t")
    assert r.returncode == 3 and path.is_dir() and str(path) in r.stderr
    assert json.loads(r.stdout)["channel"] == "terminal"


def test_session_brief_from_stdin_and_file(tmp_path, home, repo):
    cli, log = fake_cli(tmp_path, "orca")
    env = {"ORCA_CLI_COMMAND": str(cli)}
    ide(["session", "--name", "a", "--repo", str(repo), "-"], home, env, stdin=BRIEF)
    file = tmp_path / "brief.txt"
    file.write_text(BRIEF)
    ide(["session", "--name", "b", "--repo", str(repo), "--brief-file", str(file)], home, env)
    assert [c[c.index("--prompt") + 1] for c in calls(log) if "--prompt" in c] == [BRIEF, BRIEF]


def test_session_denied_if_dir_exists(tmp_path, home, repo):
    cli, log = fake_cli(tmp_path, "orca")
    existing = expected_worktree(home, repo, "already")
    existing.mkdir(parents=True)
    r = ide(["session", "--name", "already", "--repo", str(repo), "b"], home, {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 2 and "already exists" in r.stderr and not calls(log)
    assert not (existing / ".git").exists()


def test_session_name_is_normalized_and_bounded(home, repo):
    r = ide(["session", "--name", "É" * 10 + "-" + "a" * 60, "--repo", str(repo), "b"], home)
    dirs = [p.name for p in (home / "orca" / "workspaces" / repo.name).iterdir()]
    assert len(dirs) == 1 and len(dirs[0]) <= 40 and dirs[0].startswith("eeeeeeeeee-a")


def test_session_from_cwd_with_explicit_base(home, repo):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
                    "--allow-empty", "-m", "two"], check=True)
    r = ide(["session", "--name", "c", "--base", "HEAD~1", "b"], home, cwd=repo)
    path = expected_worktree(home, repo, "c")
    first = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD~1"], capture_output=True,
                             text=True).stdout
    head = subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    assert r.returncode == 3 and head == first


def test_session_outside_repo_exits_2(tmp_path, home):
    d = tmp_path / "empty"
    d.mkdir()
    assert ide(["session", "--name", "a", "b"], home, cwd=d).returncode == 2


def test_session_dry_run_creates_nothing(tmp_path, home, repo):
    r = ide(["session", "--name", "sec", "--repo", str(repo), "--dry-run", "--channel", "orca", BRIEF], home)
    path = expected_worktree(home, repo, "sec")
    assert r.returncode == 0 and not path.exists()
    lines = r.stdout.splitlines()
    assert any(l.startswith("git -C") and "worktree add" in l and str(path) in l for l in lines)
    assert any("agent launch" in l for l in lines)
    assert any("repo set" in l and "--external-worktree-visibility show" in l for l in lines)


# --- t3 ---

@pytest.mark.parametrize("env,expected", [
    ({"T3CODE_THREAD_ID": "th"}, "t3"),
    ({"T3CODE_THREAD_ID": "th", "ORCA_TERMINAL_HANDLE": "x", "TERM_PROGRAM": "Orca"}, "t3"),
    ({"CLAUDE_CODE_ENTRYPOINT": "t3-code"}, "t3"),
    ({"T3CODE_THREAD_ID": ""}, "terminal"),
])
def test_channel_t3(home, env, expected):
    r = ide(["channel"], home, env)
    assert (r.returncode, r.stdout.strip()) == (0, expected)


def fake_t3(tmp_path, add_code=0, start_code=0, worktree=True):
    """Fake t3: logs its argv; `thread show` returns the worktree (or null if worktree is False)."""
    log = tmp_path / "t3.log"
    script = tmp_path / "t3"
    wt = str(tmp_path / "t3-worktree") if worktree else None
    script.write_text(
        "#!/usr/bin/env python3\nimport json, sys\n"
        "open(%r, 'a').write(repr(sys.argv[1:]) + '\\n')\n"
        "sub = ' '.join(sys.argv[1:3])\n"
        "if sub == 'project add': sys.exit(%d)\n"
        "if sub == 'thread start':\n"
        "    if %d: sys.exit(%d)\n"
        "    print(json.dumps({'threadId': 'th-1', 'projectId': 'p', 'runId': 'r'}))\n"
        "if sub == 'thread show':\n"
        "    wt = %r\n"
        "    print(json.dumps({'thread': {'worktreePath': wt, 'branch': 'feat-x' if wt else None, 'link': 'https://t/th-1'}}))\n"
        % (str(log), add_code, start_code, start_code, wt))
    script.chmod(0o755)
    return {"T3CODE_THREAD_ID": "me", "T3CODE_CLI_PATH": str(script), "AGENTKIT_T3_WAIT": "1"}, log, wt


def test_session_t3(tmp_path, home, repo):
    env, log, wt = fake_t3(tmp_path)
    r = ide(["session", "--name", "Feat X", "--repo", str(repo), "--title", "Feat", BRIEF], home, env)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout.splitlines()[0]) == {
        "channel": "t3", "path": wt, "branch": "feat-x", "thread": "th-1", "link": "https://t/th-1"}
    add, start = calls(log)[:2]
    assert add == ["project", "add", str(repo)]
    assert start == ["thread", "start", str(repo), BRIEF, "--worktree", "main", "--branch", "feat-x",
                     "--title", "Feat", "--json"]
    assert not (home / "orca").exists()


@pytest.mark.parametrize("args,expected", [
    (["--agent", "claude", "--model", "m", "--effort", "high"],
     ["--provider", "claudeAgent", "--model", "m", "--option", "effort=high"]),
    (["--agent", "codex", "--model", "m", "--effort", "low"],
     ["--provider", "codex", "--model", "m", "--option", "reasoningEffort=low"]),
    (["--agent", "pi", "--model", "m", "--effort", "low"],
     ["--provider", "pi", "--model", "m", "--option", "thinking=low"]),
    (["--agent", "claude", "--effort", "high"], []),
])
def test_session_t3_model(tmp_path, home, repo, args, expected):
    env, log, _ = fake_t3(tmp_path)
    r = ide(["session", "--name", "m", "--repo", str(repo)] + args + ["b"], home, env)
    assert r.returncode == 0, r.stderr
    start = calls(log)[1]
    if expected:
        assert start[-len(expected) - 1:-1] == expected
    else:
        assert "--provider" not in start and "--option" not in start


def test_session_t3_existing_project(tmp_path, home, repo):
    env, log, _ = fake_t3(tmp_path, add_code=1)
    assert ide(["session", "--name", "a", "--repo", str(repo), "b"], home, env).returncode == 0


def test_session_t3_start_failure(tmp_path, home, repo):
    env, log, _ = fake_t3(tmp_path, start_code=7)
    assert ide(["session", "--name", "a", "--repo", str(repo), "b"], home, env).returncode == 7


def test_session_t3_no_worktree_exits_4(tmp_path, home, repo):
    env, log, _ = fake_t3(tmp_path, worktree=False)
    r = ide(["session", "--name", "a", "--repo", str(repo), "b"], home, env)
    assert r.returncode == 4 and "th-1" in r.stderr and "worktree" in r.stderr


def test_open_t3(tmp_path, home):
    env, log, _ = fake_t3(tmp_path)
    r = ide(["open", "http://x"], home, env)
    assert r.returncode == 3 and "preview_open" in r.stderr and not calls(log)


def test_state_t3_publishes_nothing(tmp_path, home):
    env, log, _ = fake_t3(tmp_path)
    r = ide(["state", "x"], home, env)
    assert r.returncode == 0 and "no card under t3" in r.stdout and not calls(log)


@pytest.mark.parametrize("command", [[sys.executable, str(IDE), "clean"],
                                     [str(BIN.parent / "scripts" / "clean-worktree.sh")]])
def test_clean_t3_worktree_deletes_nothing(home, command):
    wt = home / ".t3" / "worktrees" / "p" / "wt"
    wt.mkdir(parents=True)
    env = dict({k: v for k, v in os.environ.items() if not k.startswith(("ORCA_", "T3CODE_"))}, HOME=str(home))
    r = subprocess.run(command + [str(wt)], capture_output=True, text=True, env=env)
    assert r.returncode == 0 and "T3 manages" in r.stdout and wt.is_dir()


def test_other_entrypoint_variable_is_not_t3(home):
    assert ide(["channel"], home, {"OTHER_CODE_ENTRYPOINT": "t3-code"}).stdout.strip() == "terminal"


def test_session_t3_missing_cli_exits_3(tmp_path, home, repo):
    env = {"T3CODE_THREAD_ID": "me", "T3CODE_CLI_PATH": str(tmp_path / "absent")}
    r = ide(["session", "--name", "a", "--repo", str(repo), "b"], home, env)
    assert r.returncode == 3 and "Traceback" not in r.stderr


def test_clean_t3_symlinked_storage_deletes_nothing(tmp_path, home):
    real = tmp_path / "disk"
    (real / "p" / "wt").mkdir(parents=True)
    (home / ".t3").mkdir()
    (home / ".t3" / "worktrees").symlink_to(real)
    wt = home / ".t3" / "worktrees" / "p" / "wt"
    env = dict(os.environ, HOME=str(home))
    r = subprocess.run([str(BIN.parent / "scripts" / "clean-worktree.sh"), str(wt)], capture_output=True, text=True, env=env)
    assert r.returncode == 0 and "T3 manages" in r.stdout and wt.is_dir()


def test_clean_t3_worktree_already_removed_exits_0(home):
    env = dict(os.environ, HOME=str(home))
    gone = str(home / ".t3" / "worktrees" / "p" / "gone")
    r = subprocess.run([str(BIN.parent / "scripts" / "clean-worktree.sh"), gone], capture_output=True, text=True, env=env)
    assert r.returncode == 0 and "T3 manages" in r.stdout


@pytest.mark.parametrize("value", ["nan", "inf", "-1", "abc"])
def test_t3_wait_stays_finite(value):
    assert load_module(IDE, "ide_wait").t3_wait({"AGENTKIT_T3_WAIT": value}) == 120
