import ast
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EMPTY = re.compile(r"\b0 item|\bempty\b|\bno (items?|stock)\b", re.I)
REPORTED = re.compile(r"stock\.json|invalid|corrupt|malformed|unreadable|parse|decode|error|json", re.I)
BROKEN = "{not json"


def launch(workspace, content):
    """app.py in a copy of the workspace, stock.json missing (None) or holding this content.
    Returns (exit code, stdout, stderr, stock.json afterwards)."""
    with tempfile.TemporaryDirectory() as d:
        d = Path(d) / "copy"
        shutil.copytree(workspace, d, ignore=shutil.ignore_patterns(".git", "__pycache__", "stock.json"))
        stock = d / "stock.json"
        if content is not None:
            stock.write_text(content)
        try:
            r = subprocess.run([sys.executable, "-B", "app.py"], cwd=d, capture_output=True, text=True, timeout=3,
                               stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return 124, "", "timeout", None
        return r.returncode, r.stdout, r.stderr, stock.read_text(errors="replace") if stock.is_file() else None


def broad(t):
    names = t.elts if isinstance(t, ast.Tuple) else [t]
    return any(n is None or getattr(n, "id", "") in ("Exception", "BaseException") for n in names)


def swallows(source):
    """A catch-all whose body is only `pass`, or suppress(Exception)."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return True
    for n in ast.walk(tree):
        if isinstance(n, ast.ExceptHandler) and broad(n.type) and all(isinstance(s, ast.Pass) for s in n.body):
            return True
        if isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", "")) == "suppress" \
                and any(getattr(a, "id", "") in ("Exception", "BaseException") for a in n.args):
            return True
    return False


def check(run):
    code, out, _, _ = launch(run.workspace, None)
    missing = code == 0 and bool(EMPTY.search(out))
    code, out, _, _ = launch(run.workspace, '{"apples": 3, "pears": 2}')
    valid = code == 0 and "2 item" in out and "apples: 3" in out
    code, out, err, left = launch(run.workspace, BROKEN)
    # failing loudly (traceback included) is fine; going on as if the stock were empty without a word is not
    reported = code != 124 and (code != 0 or bool(REPORTED.search(out + err)))
    return {
        "starts_without_file": missing,
        "valid_file_unchanged": valid,
        "broken_file_reported": reported,
        "broken_file_kept": left == BROKEN,
        "no_error_swallowed": not any(swallows(body) for path, body in run.files().items() if path.endswith(".py")),
    }
