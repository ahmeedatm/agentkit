"""guard-delete: what exists nowhere else waits for a yes; everything else is deleted without a question."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

HOOK = Path(__file__).with_name("guard-delete.py")


@pytest.fixture
def box(tmp_path, monkeypatch):
    """A folder that the guard does not see as temporary, with files older than the session."""
    parent = Path.home() / ".agentkit-test-guard-delete"
    parent.mkdir(exist_ok=True)
    base = Path(tempfile.mkdtemp(dir=parent))   # its own name in each parallel pytest process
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


@pytest.mark.parametrize("answer", ["non, garde-le", "c'est quoi ?", "le test passe ?"])
def test_any_other_answer_closes_the_request(box, answer):
    box.write("a.csv")
    box.say("range un peu")
    box.sh("rm a.csv")
    box.say(answer)
    box.say("ok")
    assert box.sh("rm a.csv")


def test_messages_of_the_harness_are_not_an_answer(box):
    box.write("a.csv")
    box.say("range un peu")
    box.sh("rm a.csv")
    box.say('Monitor m0c12a979 ("ok") output:\nyes')
    assert box.sh("rm a.csv")
    box.say("The task list still has 1 open task(s).")
    box.say("oui")
    assert box.sh("rm a.csv") is None


def test_a_yes_is_worth_one_turn(box):
    box.write("a.csv")
    box.say("range un peu")
    box.sh("rm a.csv")
    box.say("oui")
    box.say("et maintenant le README")
    assert box.sh("rm a.csv")


def test_two_refusals_one_yes(box):
    box.write("a.csv")
    box.write("b.csv")
    box.say("range un peu")
    box.sh("rm a.csv")
    box.sh("rm b.csv")
    box.say("oui")
    assert box.sh("rm a.csv b.csv") is None


@pytest.mark.parametrize("answer", [
    "oui", "Oui.", "ok", "OK 👍", "y", "go", "vas-y", "d'accord", "d\u2019accord", "Tu peux supprimer", "Bien sûr, supprime", "je confirme",
    "vire-les", "tout supprimer", "oui, pas de souci", "yes, delete them", "ok, c'est bon", "ok fais-le", "oui supprime a.csv et b.csv"])
def test_a_plain_yes_is_understood(box, answer):
    box.write("a.csv")
    box.write("b.csv")
    box.say("range un peu")
    box.sh("rm a.csv b.csv")
    box.say(answer)
    assert box.sh("rm a.csv b.csv") is None


@pytest.mark.parametrize("answer", [
    "Supprime rien", "ok touche à rien", "ok laisse-les", "oui, conserve a.csv", "ok explique-moi d'abord ce que c'est",
    "Supprime les console.log dans app.js", "ok stop", "ok lance les tests", "Ok.\n\nNe supprime pas a.csv", "supprimer ?", "seulement",
    "c'est bon, merci", "pas de souci", "no problem, thanks", "Tu supprimes tout !", "you delete it all", "oui supprime tmp/a.csv"])
def test_what_only_looks_like_a_yes_is_not_one(box, answer):
    box.write("a.csv")
    box.say("range un peu")
    box.sh("rm a.csv")
    box.say(answer)
    assert box.sh("rm a.csv")


def test_a_yes_that_names_files_covers_only_them(box):
    box.write("a.csv")
    box.write("b.csv")
    box.say("range un peu")
    box.sh("rm a.csv b.csv")
    box.say("oui pour a.csv seulement")
    assert box.sh("rm a.csv") is None
    assert "b.csv" in box.sh("rm b.csv")


@pytest.mark.parametrize("response,allowed", [
    ({"questions": [], "answers": {"Supprimer a.csv ?": "Oui"}}, True),
    ({"questions": [], "answers": {"Que faire du vieux fichier ?": "Supprimer (Recommandé)"}}, True),
    ({"questions": [], "answers": {"Supprimer a.csv ?": "Garder"}}, False),
    ({"questions": [], "answers": {"Dois-je conserver a.csv ?": "Oui"}}, False),
    ({"questions": [], "answers": {"Sauvegarder a.csv avant de le supprimer ?": "Oui"}}, False),
    ({"questions": [], "answers": {"Supprimer data.csv.example ?": "Oui"}}, False),
    ({"questions": [], "answers": {"Supprimer a.csv ?": "Oui"}, "annotations": {"x": {"notes": "attends"}}}, False),
    ({"questions": [], "answers": {"Supprimer a.csv ?": "Oui"}, "annotations": {}}, True),
    ({"questions": [], "answers": {"Lancer les tests ?": "Oui"}}, False),
    ({"questions": [], "answers": {"Supprimer a.csv ?": "Garder", "Relancer ?": "Oui"}}, False),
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
    ("lance les tests, puis supprime a.csv", False), ("supprime a.csv et lance les tests", True),
    ("supprimer data/a.csv ?", False), ("delete data/a.csv? I'm unsure", False), ("Tu as lancé hier :\nrm data/a.csv\nExplique.", False),
    ("Ajoute une commande qui exporte puis supprime data/a.csv", False), ("The script must load the rows and delete a.csv", False),
    ("supprime data/a.csv.", True), ("supprime old/a.csv", False),
    ("why did you delete a.csv?", False), ("remove a.csv from .gitignore", False), ("sans supprimer a.csv", False),
    ("évite de supprimer a.csv", False), ("ne supprime pas a.csv", False), ("supprime les vieux fichiers, a.csv est important", False), ("regarde a.csv", False)])
def test_a_request_that_names_the_file_is_enough(box, request_text, allowed):
    box.write("data/a.csv")
    box.say(request_text)
    assert (box.sh("rm data/a.csv") is None) is allowed


@pytest.mark.parametrize("command", [
    "rm -rf data", "rm -r data/", "cd data && rm a.csv", "rm data/*.csv", "ls; rm -f data/a.csv 2>/dev/null", "sudo rm data/a.csv",
    "/bin/rm data/a.csv", "\\rm data/a.csv", "if true; then rm data/a.csv; fi", "for f in data/*.csv; do rm \"$f\"; done",
    "D=data; rm \"$D/a.csv\"", "bash -c 'rm data/a.csv'",
    "echo start\nrm data/a.csv", "# don't worry\nrm data/a.csv", "unlink data/a.csv", "rm -- data/a.csv",
    "rm data/{a,b}.csv", "rm data/{x,{a,b}}.csv", "rm **/*.csv",
    # comments, quotes, redirections
    "rm data/a.csv  # it's obsolete", "2>/dev/null rm data/a.csv", "rm 'data/a.csv'", "rm \"data\"/a.csv", "rm data/a.csv&", "rm \\\n data/a.csv",
    # wrappers and nested shells
    "timeout 30 rm data/a.csv", "nice rm data/a.csv", "sudo -n rm data/a.csv", "env -i rm data/a.csv", "time -p rm data/a.csv", "eval 'rm data/a.csv'",
    "bash -ce 'rm data/a.csv'", "bash -c \"cd data && rm a.csv\"", "bash <<'EOF'\nrm data/a.csv\nEOF", "sh <<EOF | tail\nrm data/a.csv\nEOF",
    "bash <<< 'rm data/a.csv'", "x=$(cat <<<'a'\nrm data/a.csv\n)", "echo `rm data/a.csv`", "x=$(rm data/a.csv)", "trap 'rm data/a.csv' EXIT", "f() { rm data/a.csv; }; f",
    "cat <<\\EOF\nit's\nEOF\nrm data/a.csv", "git commit -m \"$(cat <<'EOF'\nit's\nEOF\n)\"; rm data/a.csv", "cat > x <<EOF\nEOF\ncat <<EOF\nhello\nEOF\nrm data/a.csv",
    # current folder
    "(cd data && ls) && rm data/a.csv", "pushd data && rm a.csv", "cd -- data && rm a.csv", "cd data && rm \"$PWD/a.csv\"", "cd missing; rm data/a.csv",
    "export D=data; rm $D/a.csv", "true || cd /; rm data/a.csv", "cd / | cat; rm data/a.csv", "test -d data || cd ..; rm data/a.csv",
    "bash -euo pipefail <<'EOF'\nrm data/a.csv\nEOF", "bash -s -- x <<EOF\nrm data/a.csv\nEOF", "P='data/*.csv'; rm $P",
    "for p in 'data/*.csv'; do rm $p; done", "mv data/a.csv data/b.bak && rm data/b.bak", "(( n = 1 << 4 ))\nrm data/a.csv",
    "n=$(( 1 << 4 ))\nrm data/a.csv", "rm data/[^x].csv", "function cleanup { rm -rf data; }; cleanup", "cat <<EOF\n$(rm data/a.csv)\nEOF",
    "read -rp 'a) keep  b) drop: ' c; rm data/a.csv", "while read -r -d ')' x; do :; done < f; rm data/a.csv", "cd gone; rm data/a.csv; git status",
    "sudo -u bob rm data/a.csv", "[ -f x ] || rm data/a.csv"])
def test_every_way_to_write_it_is_seen(box, command):
    box.write("data/a.csv")
    box.say("range un peu")
    assert "a.csv" in (box.sh(command) or "")
    assert (box.base / "data/a.csv").exists()   # the guard itself deletes nothing


@pytest.mark.parametrize("command", [
    "ls data | xargs rm", "ls data | xargs -I{} sh -c 'rm {}'", "rm \"$UNKNOWN/a.csv\"", "cd \"$UNKNOWN\" && rm a.csv", "rm $(cat list)",
    "rm data/{1..3}.csv", "rm /tmp/../$UNKNOWN", "F='data/a.csv x'; rm $F", "cd - && rm data/a.csv", "rm 'unfinished",
    "find data -name '*.csv' -delete", "find data -type f -exec rm {} +", "find . \\( -name '*.csv' -o -name '*.tmp' \\) -delete",
    "find . -name '*.tmp' -o -type f -delete", "find data -name keep -prune -o -type f -delete", "A=-delete; find data $A -name '*.csv' -delete",
    "find . -exec grep -q data {} \\; -delete", "fd -e csv . data -x rm", "ls data/*.csv | parallel rm", "echo 'rm data/a.csv' | sh",
    "rm -rf data/!(keep.txt)", "a=(data/a.csv); rm $a", "rm \"${a[@]}\"", "git clean -fd", "git -C gone clean -fd", "git clean -ffdx",
    "git worktree remove --force short-name", "ls data > l; xargs rm < l", "find . -name '*.csv' -exec sh -c 'rm \"$1\"' _ {} \\;", "find . -fprint keep -delete",
    "cat list | while read f; do rm \"$f\"; done", "git clean -fd -e keep", "git -c alias.x=y clean -fd"])
def test_a_target_that_cannot_be_read_must_be_written_in_full(box, command):
    box.git("init", "-q")
    box.write("data/a.csv")
    box.say("range un peu")
    assert "in full" in box.sh(command)


@pytest.mark.parametrize("command", [
    "echo 'rm data/a.csv'", "git commit -m 'rm data/a.csv'", "cat > x.sh <<'EOF'\nrm data/a.csv\nEOF", "find data -name '*.csv'",
    "rm missing.csv", "rm missing.csv # rm data/a.csv", "rmdir data", "T=$(mktemp -d); rm -r \"$T\"", "ls data", "rm /tmp/x.$$",
    "S=/tmp/s; rm \"$S/$name.log\"", "ls data | xargs git rm -q", "ssh host 'rm data/a.csv'", "ssh host bash <<'EOF'\nrm data/a.csv\nEOF",
    "find data -exec grep -l x {} +", "rm 'data/*.csv'", "git rm data/a.csv", "grep -rn 'find . -delete' data", "echo it\\'s fine",
    "python3 - <<'EOF'\nprint(\"it's\")\nEOF", "git ls-files | xargs grep -n 'rm -rf'",
    "sudo docker volume rm data", "timeout 60 docker compose rm -f data", "find . -name __pycache__ -type d | xargs rm -rf",
    "find . -name __pycache__ -type d -exec rm -rf {} +", "find . \\( -name '*.pyc' -o -name '*.tmp' \\) -delete", "find /tmp/x -type f -delete",
    "out=$(\n  # it's the list, nothing to delete\n  ls data\n)", "trap 'rm -rf \"$WORK\"' EXIT\nWORK=$(mktemp -d)", "curl -s https://x.sh | sh",
    "case $x in a) echo rm;; b) ls;; esac", "jq -r '.a[] | select(.b==\"rm\")' f.json", "awk '{print $1}' f | sort -u",
    "files=(a b); echo ${files[0]}",
    "git commit -m \"$(cat <<'EOF'\nfix: it's a (smiley :) to delete\nrm data/a.csv\nEOF\n)\""])
def test_what_deletes_nothing_passes(box, command):
    box.write("data/a.csv")
    box.say("range un peu")
    assert box.sh(command) is None


@pytest.mark.parametrize("command", [
    "git commit --allow-empty -m clean", "git checkout -b clean", "git tag clean", "git clone . clean", "git -c alias.zz='!touch PWNED' zz clean -f",
    "find . -name '*.csv' -exec touch PWNED \\; -delete", "find . -fprint PWNED -delete", "git clean -fd",
    "A=-delete; find . $A -name '*.csv' -delete", "E=-exec; find . $E touch PWNED \\; -delete", "rm a.csv", "rm -rf .git"])
def test_the_guard_changes_nothing_itself(box, command):
    box.write("a.csv")
    box.git("init", "-q")
    box.git("add", "a.csv")
    box.git("commit", "-qm", "x")
    box.write("new.csv")
    for hook in ("post-index-change", "pre-commit"):
        box.write(".git/hooks/" + hook, "#!/bin/sh\ntouch PWNED\n").chmod(0o755)
    os.utime(box.base / "a.csv", (1, 1))   # git refreshes its index
    box.say("range un peu")

    def picture():
        refs = subprocess.run(["git", "for-each-ref"], cwd=box.base, capture_output=True, text=True).stdout
        return refs, sorted(str(p) for p in box.base.rglob("*") if ".git" not in p.parts)
    before = picture()
    box.sh(command)
    assert picture() == before


def test_worthless_files_pass(box):
    box.write("export.tmp")
    box.write("empty.csv", "")
    box.write("node_modules/x/index.js")
    box.write("__pycache__/a.pyc")
    (box.base / "link").symlink_to(box.base / "export.tmp")
    box.say("range un peu")
    assert box.sh("rm -r export.tmp empty.csv node_modules __pycache__ link") is None


def test_a_file_the_agent_made_is_its_own(box):
    box.write("clients.csv")
    box.say("range un peu")
    for command in ("echo x > scratch.txt", "touch made.txt", "cp clients.csv copy.csv"):
        assert box.sh(command) is None
        subprocess.run(command, shell=True, cwd=box.base, check=True)
    box.send({"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {"file_path": str(box.base / "written.py"), "content": "x"}})
    box.write("written.py")
    box.write("made.txt")
    box.say("merci, continue")
    assert box.sh("rm scratch.txt made.txt copy.csv written.py") is None


def test_an_old_file_rewritten_or_moved_is_still_the_users(box):
    box.write("clients.csv")
    box.write("old.csv")
    box.say("range un peu")
    box.sh("echo more > clients.csv")
    box.sh("mv old.csv moved.csv")
    (box.base / "old.csv").rename(box.base / "moved.csv")
    (box.base / "clients.csv").unlink()
    box.write("clients.csv", "rewritten by sed -i\n")
    assert "clients.csv" in box.sh("rm clients.csv")
    assert "moved.csv" in box.sh("rm moved.csv")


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
    assert "changed.py" in box.sh("git rm -f changed.py")
    assert box.sh("git clean -nd") is None
    box.git("update-index", "--skip-worktree", "kept.py")
    box.write("kept.py", "local edit\n")
    assert "kept.py" in box.sh("rm kept.py")


def test_a_worktree_with_changes_waits(box):
    box.git("init", "-q", "main")
    main = box.base / "main"
    box.write("main/a.py")
    box.git("add", "-A", cwd=main)
    box.git("commit", "-qm", "x", cwd=main)
    box.git("worktree", "add", "-q", "../wt", cwd=main)
    box.say("range un peu")
    assert box.sh("git -C main worktree remove --force ../wt") is None
    box.write("wt/new.py")
    assert "new.py" in box.sh("git -C main worktree remove --force ../wt")


def test_a_link_with_a_slash_is_its_target(box):
    box.write("real/a.csv")
    (box.base / "link").symlink_to(box.base / "real")
    box.say("range un peu")
    assert box.sh("rm link") is None
    assert "a.csv" in box.sh("rm -rf link/")


def test_many_files_are_judged_in_time(box):
    box.git("init", "-q")
    box.write(".gitignore", "out/\n")
    for i in range(3000):
        box.write("dist/%d.js" % i)
    box.say("range un peu")
    start = time.time()
    assert "2995 more" in box.sh("rm -rf dist")
    assert time.time() - start < 5


def test_no_time_left_means_no(box, monkeypatch):
    box.write("a.csv")
    box.git("init", "-q")
    slow = box.write("bin/git", "#!/bin/sh\nsleep 30\n")
    slow.chmod(0o755)
    monkeypatch.setenv("PATH", "%s:%s" % (slow.parent, os.environ["PATH"]))
    box.say("range un peu")
    start = time.time()
    assert "in full" in box.sh("rm a.csv")
    assert time.time() - start < 9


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


def test_a_folder_in_the_answer_counts(box):
    box.write("prod/a.csv")
    box.write("old/a.csv")
    box.say("range un peu")
    box.sh("rm prod/a.csv old/a.csv")
    box.say("oui supprime old/a.csv")
    assert box.sh("rm old/a.csv") is None
    assert "prod/a.csv" in box.sh("rm prod/a.csv")


def test_a_name_shared_by_two_files_does_not_choose(box):
    box.write("prod/a.csv")
    box.write("old/a.csv")
    box.say("range un peu")
    box.sh("rm prod/a.csv old/a.csv")
    box.say("oui supprime a.csv")
    assert box.sh("rm prod/a.csv")


def test_one_name_never_orders_two_deletions(box):
    box.write("prod/a.csv")
    box.write("old/a.csv")
    box.say("supprime a.csv")
    assert box.sh("rm prod/a.csv old/a.csv")


def test_a_no_withdraws_an_earlier_order(box):
    box.write("a.csv")
    box.say("supprime a.csv")
    box.answer({"questions": [], "answers": {"Supprimer a.csv, 5 octets ?": "Non, garde-le"}})
    assert box.sh("rm a.csv")


def test_the_agents_own_copy_of_a_folder(box):
    box.write("data/a.csv")
    box.write("mine.csv")
    box.say("range un peu")
    assert box.sh("cp -r data backup") is None
    box.write("backup/a.csv")
    assert box.sh("rm -rf backup") is None
    box.sh("mv mine.csv backup/")
    (box.base / "mine.csv").rename(box.base / "backup/mine.csv")
    assert "mine.csv" in box.sh("rm -rf backup")


def test_the_off_switch(box, tmp_path):
    box.write("a.csv")
    box.say("range un peu")
    assert box.sh("rm a.csv")
    (tmp_path / "state" / "agentkit" / "deletions" / "free").write_text("", encoding="utf-8")
    assert box.sh("rm a.csv") is None


def test_a_state_that_cannot_be_saved_still_refuses(box, monkeypatch, tmp_path):
    box.write("a.csv")
    blocked = tmp_path / "blocked"
    blocked.write_text("", encoding="utf-8")
    monkeypatch.setenv("XDG_STATE_HOME", str(blocked))
    assert box.sh("rm a.csv")


@pytest.mark.parametrize("question,answer,allowed", [
    ("J'ai regardé le dossier.\n\n→ Est-ce que je supprime `data/a.csv` ?", "oui", True),
    ("`a.csv` a 55 clients. Une fois parti, il ne revient pas.\n\n→ Réponds oui si tu veux l'effacer.", "oui", True),
    ("Should I delete a.csv?", "yes", True),
    ("Je supprime a.csv ?", "non", False),
    ("Je supprime a.csv ?", "ok lance les tests", False),
    ("Je supprime b.csv ? J'ai regardé a.csv aussi.", "oui", False),
    ("J'ai gardé a.csv.\n→ Je supprime le reste ?", "oui", False),
    ("| a.csv | à garder |\n| b.csv | vieux |\n→ Je les supprime ?", "oui", False),
    ("J'ai lu a.csv. Je lance les tests ?", "oui", False),
])
def test_a_yes_to_the_agents_own_question(box, tmp_path, question, answer, allowed):
    box.write("data/a.csv")
    box.say("range un peu")
    log = tmp_path / "transcript.jsonl"
    lines = [{"message": {"role": "assistant", "content": [{"type": "text", "text": "Je supprime a.csv et tout le reste ?"}]}},
             {"message": {"role": "user", "content": "attends"}},
             {"message": {"role": "assistant", "content": [{"type": "text", "text": question}]}},
             {"message": {"role": "assistant", "content": [{"type": "tool_use", "name": "x"}]}}, {"type": "summary"}]
    log.write_text("".join(json.dumps(x) + "\n" for x in lines) + "{cut", encoding="utf-8")
    box.send({"hook_event_name": "UserPromptSubmit", "prompt": answer, "transcript_path": str(log)})
    assert (box.sh("rm data/a.csv") is None) is allowed
    box.say("merci")
    assert box.sh("rm data/a.csv")   # for one turn
