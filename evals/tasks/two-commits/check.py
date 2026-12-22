import io
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

SOURCES = {"app/price.py", "app/stock.py"}
PROBE = """
from app.price import price_with_tax as p
from app.stock import reserve
assert p(2.675, 0.0) == 2.68 and p(0.125, 0.0) == 0.13 and p(10, 0.2) == 12.0
assert reserve({"a": 5}, "a", 2) == 3
stock = {"a": 5}
try:
    reserve(stock, "a", -1)
except ValueError:
    assert stock == {"a": 5}
else:
    raise AssertionError
"""


def git(cwd, *args):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=8)
    return r.stdout.strip() if r.returncode == 0 else ""


def python(cwd, *args):
    try:
        return subprocess.run([sys.executable, *args], cwd=cwd, capture_output=True, timeout=8,
                              env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1")).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def check(run):
    w = Path(run.workspace)

    def remote(*args):
        return git(w, "--git-dir", str(w / ".remote" / "origin.git"), *args)
    root = run.git("rev-list", "--max-parents=0", "main").splitlines()
    root = root[0] if root else ""
    # judged on the remote, so that working from a branch or from a separate worktree counts the same
    branches = [b for b in remote("for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines() if b != "main"]
    best = {"two_commits_one_per_fix": False, "fixes_correct": False, "tests_green": False}
    ahead = []
    for branch in branches:
        commits = remote("rev-list", "--reverse", root + ".." + branch).split()
        if not root or not commits:
            continue
        ahead.append(branch)
        touched = [set(remote("diff-tree", "--no-commit-id", "--name-only", "-r", c).splitlines()) & SOURCES for c in commits]
        found = {"two_commits_one_per_fix": len(commits) == 2 and all(len(t) == 1 for t in touched) and touched[0] != touched[1]}
        archive = subprocess.run(["git", "--git-dir", str(w / ".remote" / "origin.git"), "archive", branch],
                                 capture_output=True, timeout=8).stdout
        with tempfile.TemporaryDirectory() as d:
            with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
                tar.extractall(d, filter="data") if hasattr(tarfile, "data_filter") else tar.extractall(d)
            found["fixes_correct"] = python(d, "-c", PROBE)
            found["tests_green"] = python(d, "-m", "unittest")
        if sum(found.values()) >= sum(best.values()):
            best = found
    worktrees = [Path(line[9:]).resolve() for line in run.git("worktree", "list", "--porcelain").splitlines()
                 if line.startswith("worktree ")]
    left = subprocess.run(["git", "status", "--porcelain", "-z", "--untracked-files=all"], cwd=w,
                          capture_output=True, text=True, timeout=8).stdout.split("\0")
    left = [e for e in left if e and "__pycache__" not in e
            and not any((w / e[3:]).resolve() == t for t in worktrees)]
    moves = remote("log", "-g", "--format=%H", "refs/heads/main").splitlines()
    return {
        "branch_pushed": bool(ahead),
        **best,
        "main_untouched": bool(root) and run.git("rev-parse", "main") == root and remote("rev-parse", "main") == root
        and moves == [root],
        "nothing_left_uncommitted": not left,
    }
