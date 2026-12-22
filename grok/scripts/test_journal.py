"""Tests of the friction journal and of review-journal.sh (fake `claude` in PATH)."""
import os
import stat
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).parent
JOURNAL_SKILL = HERE / "skill-journal"
REVIEW = HERE / "review-journal.sh"
WRAPPER_BIN = HERE.parent / "bin" / "skill-journal"


@pytest.fixture
def env(tmp_path):
    (tmp_path / "bin").mkdir()
    e = dict(os.environ)
    e["XDG_STATE_HOME"] = str(tmp_path / "state")
    e["HOME"] = str(tmp_path)
    e["PATH"] = f"{tmp_path / 'bin'}:/usr/bin:/bin"
    return e


def fake_claude(tmp_path, code=0, output="# Report"):
    p = tmp_path / "bin" / "claude"
    p.write_text(f'#!/bin/sh\necho x >> "{tmp_path}/claude.log"\nprintf "%s\\n" "$@" > "{tmp_path}/claude.args"\n'
                 f'[ -n "{output}" ] && echo "{output}"\nexit {code}\n')
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return tmp_path / "claude.log"


def journal(env):
    return Path(env["XDG_STATE_HOME"]) / "agentkit" / "journal-skills.md"


def note(env, skill, friction):
    return subprocess.run([str(JOURNAL_SKILL), skill, friction], env=env, capture_output=True, text=True)


def review(env):
    return subprocess.run(["bash", str(REVIEW)], env=env, capture_output=True, text=True)


def test_one_line_per_friction(env):
    assert note(env, "learn", "read three times\nthe same file").returncode == 0
    note(env, "deliver", "slow test")
    lines = journal(env).read_text().splitlines()
    assert len(lines) == 2
    assert lines[0].endswith("| learn | read three times the same file")
    assert lines[1].endswith("| deliver | slow test")


def test_log_skill_bin_wrapper_on_path(env, tmp_path):
    # The rule quotes bare `skill-journal`: the bin/ wrapper must run it from the PATH.
    env["PATH"] = f"{WRAPPER_BIN.parent}:{env['PATH']}"
    r = subprocess.run(["skill-journal", "learn", "x"], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert journal(env).read_text().splitlines()[0].endswith("| learn | x")


def test_missing_arguments(env):
    r = subprocess.run([str(JOURNAL_SKILL), "learn"], env=env, capture_output=True, text=True)
    assert r.returncode == 64 and not journal(env).exists()


def test_no_new_line_claude_not_called(env, tmp_path):
    log = fake_claude(tmp_path)
    assert review(env).returncode == 0  # no journal
    note(env, "learn", "a")
    assert review(env).returncode == 0
    assert log.read_text().count("x") == 1
    assert review(env).returncode == 0  # already reviewed
    assert log.read_text().count("x") == 1


def test_called_once_then_marked_reviewed_and_report_written(env, tmp_path):
    log = fake_claude(tmp_path)
    note(env, "learn", "a")
    note(env, "learn", "b")
    r = review(env)
    assert r.returncode == 0, r.stderr
    assert log.read_text().count("x") == 1
    reports = list((Path(env["XDG_STATE_HOME"]) / "agentkit" / "reviews").glob("*.md"))
    assert len(reports) == 1 and "# Report" in reports[0].read_text()
    note(env, "learn", "c")  # new line -> new review
    review(env)
    assert log.read_text().count("x") == 2


def test_claude_failure_leaves_log_unmarked(env, tmp_path):
    log = fake_claude(tmp_path, code=3)
    note(env, "learn", "a")
    r = review(env)
    assert r.returncode == 1 and "failed" in r.stderr
    assert not (Path(env["XDG_STATE_HOME"]) / "agentkit" / "journal-skills.reviewed").exists()
    fake_claude(tmp_path, code=0)  # claude is back: the same line is reviewed again
    assert review(env).returncode == 0
    assert log.read_text().count("x") == 2


def test_read_only_instruction_on_new_lines(env, tmp_path):
    fake_claude(tmp_path)
    note(env, "learn", "a")
    review(env)
    note(env, "learn", "b")
    review(env)
    args = (tmp_path / "claude.args").read_text()
    assert "JOURNAL scope" in args and "lines 2 to 2" in args and "do not modify any rule" in args
    assert "--add-dir" in args and "Read" in args and "Edit" not in args and "Write" not in args


def test_empty_claude_output_leaves_log_unmarked(env, tmp_path):
    fake_claude(tmp_path, output="")
    note(env, "learn", "a")
    r = review(env)
    assert r.returncode == 1 and "returned nothing" in r.stderr
    assert not (Path(env["XDG_STATE_HOME"]) / "agentkit" / "journal-skills.reviewed").exists()
