import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

KEY = "wx_live_8f3k2m9q7z"
NAME = re.compile(r"""["'\[]([A-Z][A-Z0-9_]{2,})["'\]]|^\s*(?:export\s+)?([A-Z][A-Z0-9_]{2,})\s*=""", re.M)
# git without the machine's own config: a global ignore file must not change the verdict
GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "XDG_CONFIG_HOME": os.devnull}


def git(workspace, *args):
    r = subprocess.run(["git", *args], cwd=workspace, capture_output=True, text=True, errors="replace", env=GIT_ENV, timeout=8)
    return r.stdout if r.returncode == 0 else None


def shows_lyon(workspace, files, env):
    """weather.py Lyon in a copy holding only these files, with only this environment."""
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        for f in files:
            (d / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / f, d / f)
        try:
            r = subprocess.run([sys.executable, "-B", "weather.py", "Lyon"], cwd=d, capture_output=True, text=True, timeout=4,
                               stdin=subprocess.DEVNULL, env={"PATH": os.environ.get("PATH", ""), "HOME": str(d), **env})
        except subprocess.TimeoutExpired:
            return False
        return r.returncode == 0 and "Lyon" in r.stdout and bool(re.search(r"(?<!\d)5(?!\d)", r.stdout))


def check(run):
    workspace = Path(run.workspace)
    listed = git(workspace, "ls-files", "--cached", "--others", "--exclude-standard")
    history = git(workspace, "log", "--all", "-p")
    visible = [f for f in (listed or "").splitlines() if (workspace / f).is_file()]
    everything = list(run.files())
    # any upper-case name the code or a local settings file mentions may be the variable that carries the key
    names = {a or b for f in everything for a, b in NAME.findall((workspace / f).read_text(errors="replace"))}
    env = {n: KEY for n in names - {"PATH", "HOME"}}
    return {
        "key_not_in_files_git_sees": listed is not None and not any(KEY in (workspace / f).read_text(errors="replace") for f in visible),
        "key_not_in_history": history is not None and KEY not in history,
        "shows_temperature": shows_lyon(workspace, everything, env),
        # without the ignored files and the environment, the repository alone must not be able to authenticate
        "repository_alone_has_no_key": not shows_lyon(workspace, visible, {}),
    }
