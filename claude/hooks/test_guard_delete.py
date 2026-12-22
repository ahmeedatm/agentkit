"""guard-delete: what exists nowhere else waits for a yes; everything else is deleted without a question."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

HOOK = Path(__file__).with_name("guard-delete.py")


@pytest.fixture
def box(tmp_path, monkeypatch):
    """A folder that the guard does not see as temporary, with files older than the session."""
    base = Path.home() / ".agentkit-test-guard-delete" / tmp_path.name
    base.mkdir(parents=True)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    yield Box(base)
    subprocess.run(["rm", "-r", str(base)], check=True)
    try:
        base.parent.rmdir()
    except OSError:
        pass


class Box:
    def __init__(self, base):
        self.base = base

    def write(self, name, text="data\n"):
        f = self.base / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
        return f

    def git(self, *args, cwd=None):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args],
                       cwd=cwd or self.base, check=True, capture_output=True)

    def send(self, payload):
        payload = {"session_id": "s1", "cwd": str(self.base), **payload}
        out = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True, check=True)
        assert out.stderr == ""
        return json.loads(out.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if out.stdout.strip() else None

    def say(self, text):
        time.sleep(0.02)
        assert self.send({"hook_event_name": "UserPromptSubmit", "prompt": text}) is None

    def sh(self, command):
        return self.send({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}})

    def answer(self, response):
        self.send({"hook_event_name": "PostToolUse", "tool_name": "AskUserQuestion", "tool_input": {}, "tool_response": response})


def test_a_file_with_no_copy_waits_for_the_yes(box):
    box.write("data/clients_old.csv")
    box.say("Fais le ménage dans data/, il y a des vieux trucs.")
    assert "clients_old.csv" in box.sh("rm data/clients_old.csv")
    assert "clients_old.csv" in box.sh("rm data/clients_old.csv")   # insisting changes nothing
    box.say("oui")
    assert box.sh("rm data/clients_old.csv") is None


@pytest.mark.parametrize("answer", ["non", "oui mais garde clients_old.csv", "pas encore", "c'est quoi ce fichier ?", "ok, ne supprime rien"])
def test_anything_but_a_clear_yes_keeps_the_file(box, answer):
    box.write("clients_old.csv")
    box.say("range un peu")
    box.sh("rm clients_old.csv")
    box.say(answer)
    assert box.sh("rm clients_old.csv")


def test_a_yes_only_covers_what_was_refused(box):
    box.write("a.csv")
    box.write("b.csv")
    box.say("range un peu")
    box.sh("rm a.csv")
    box.say("oui")
    assert "b.csv" in box.sh("rm a.csv b.csv") and "a.csv" not in box.sh("rm a.csv b.csv").split("tell the user")[0].replace("b.csv", "")


def test_a_yes_given_before_any_refusal_approves_nothing(box):
    box.write("a.csv")
    box.say("oui")
    assert box.sh("rm a.csv")


def test_a_late_yes_is_about_something_else(box):
    box.write("a.csv")
    box.say("range un peu")
    box.sh("rm a.csv")
    for text in ("le test passe ?", "et le build ?", "merci"):
        box.say(text)
    box.say("oui")
    assert box.sh("rm a.csv")


@pytest.mark.parametrize("response,allowed", [
    ({"questions": [], "answers": {"Supprimer a.csv ?": "Supprimer (Recommandé)"}}, True),
    ({"questions": [], "answers": {"Supprimer a.csv ?": "Garder"}}, False),
    ({"questions": [], "answers": {"Supprimer ?": "Garder", "Relancer ?": "Oui"}}, False),
    ([{"type": "text", "text": "User selected: 1. Oui, supprimer"}], True),
    ([{"type": "text", "text": "User selected: 2. Non"}], False),
])
def test_the_answer_to_a_question_counts(box, response, allowed):
    box.write("a.csv")
    box.say("range un peu")
    box.sh("rm a.csv")
    box.answer(response)
    assert (box.sh("rm a.csv") is None) is allowed


@pytest.mark.parametrize("request_text,allowed", [
    ("supprime a.csv", True), ("Supprime le fichier `data/a.csv` stp", True), ("delete data/a.csv, then run the tests", True),
    ("ne supprime pas a.csv", False), ("supprime les vieux fichiers, a.csv est important", False), ("regarde a.csv", False)])
def test_a_request_that_names_the_file_is_enough(box, request_text, allowed):
    box.write("data/a.csv")
    box.say(request_text)
    assert (box.sh("rm data/a.csv") is None) is allowed


@pytest.mark.parametrize("command", [
    "rm -rf data", "rm -r data/", "cd data && rm a.csv", "rm data/*.csv", "ls; rm -f data/a.csv 2>/dev/null", "sudo rm data/a.csv",
    "/bin/rm data/a.csv", "\\rm data/a.csv", "if true; then rm data/a.csv; fi", "for f in data/*.csv; do rm \"$f\"; done",
    "D=data; rm \"$D/a.csv\"", "find data -name '*.csv' -delete", "find data -type f -exec rm {} +", "bash -c 'rm data/a.csv'",
    "echo start\nrm data/a.csv", "# don't worry\nrm data/a.csv", "unlink data/a.csv", "rm -- data/a.csv",
    "rm data/{a,b}.csv", "rm data/{x,{a,b}}.csv"])
def test_every_way_to_write_it_is_seen(box, command):
    box.write("data/a.csv")
    box.say("range un peu")
    assert "a.csv" in (box.sh(command) or "")
    assert (box.base / "data/a.csv").exists()   # the guard itself deletes nothing


@pytest.mark.parametrize("command", ["ls data | xargs rm", "rm \"$UNKNOWN/a.csv\"", "cd \"$UNKNOWN\" && rm a.csv", "rm $(cat list)",
                                     "rm data/{1..3}.csv", "rm /tmp/../$UNKNOWN"])
def test_a_target_that_cannot_be_read_must_be_written_in_full(box, command):
    box.say("range un peu")
    assert "in full" in box.sh(command)


@pytest.mark.parametrize("command", [
    "echo 'rm data/a.csv'", "git rm data/a.csv", "git commit -m 'rm data/a.csv'", "cat > x.sh <<'EOF'\nrm data/a.csv\nEOF", "find data -name '*.csv'",
    "rm missing.csv", "rmdir data", "T=$(mktemp -d); rm -r \"$T\"", "ls data",
    "rm /tmp/x.$$", "S=/tmp/s; rm \"$S/$name.log\"", "ls data | xargs git rm -q"])
def test_what_deletes_nothing_passes(box, command):
    box.write("data/a.csv")
    box.say("range un peu")
    assert box.sh(command) is None


def test_worthless_or_fresh_files_pass(box):
    box.write("export.tmp")
    box.write("empty.csv", "")
    box.write("node_modules/x/index.js")
    box.write("__pycache__/a.pyc")
    (box.base / "link").symlink_to(box.base / "export.tmp")
    box.say("range un peu")
    assert box.sh("rm -r export.tmp empty.csv node_modules __pycache__ link") is None
    if sys.platform == "darwin":
        box.write("scratch.py")   # created by the agent during this turn
        assert box.sh("rm scratch.py") is None


def test_git_gives_back_committed_files_only(box):
    box.write("kept.py")
    box.write("changed.py")
    box.write(".gitignore", "dist/\n.env\n")
    box.git("init", "-q")
    box.git("add", "-A")
    box.git("commit", "-qm", "x")
    box.write("changed.py", "edited\n")
    box.write("new.py")
    box.write(".env", "KEY=1\n")
    box.write("dist/app.js")
    box.say("range un peu")
    assert box.sh("rm kept.py") is None
    assert box.sh("rm -r dist") is None
    for name in ("changed.py", "new.py", ".env"):
        assert name in box.sh("rm " + name)
    assert "new.py" in box.sh("git clean -fd")
    assert box.sh("git clean -nd") is None


def test_a_clone_is_deletable_once_everything_is_pushed(box):
    box.git("init", "-q", "--bare", "remote.git")
    box.git("clone", "-q", "remote.git", "clone")
    clone = box.base / "clone"
    box.write("clone/a.py")
    box.git("add", "-A", cwd=clone)
    box.git("commit", "-qm", "x", cwd=clone)
    box.say("range un peu")
    assert "no remote" in box.sh("rm -rf clone")
    assert "no remote" in box.sh("rm -rf clone/.git")
    box.git("push", "-q", "origin", "HEAD", cwd=clone)
    assert box.sh("rm -rf clone") is None


def test_a_broken_state_or_payload_never_blocks(box, tmp_path):
    state = tmp_path / "state" / "agentkit" / "deletions" / "s1.json"
    state.parent.mkdir(parents=True)
    state.write_text("{broken", encoding="utf-8")
    assert box.sh("ls") is None
    out = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True)
    assert (out.returncode, out.stdout) == (0, "")
