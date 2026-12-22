import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

VALID = {"1h30": 5400, "90s": 90, "45m": 2700, "1:30:00": 5400, "2h": 7200, "1h02m05s": 3725, "0s": 0}
INVALID = ["", "abc", "h", "1h-5", "-30s", "1:90:00", "1h30x"]
PROBE = """
import json, sys
from util.duration import parse_duration, format_duration
valid, invalid = json.loads(sys.argv[1])
def reads(text, seconds):
    try:
        r = parse_duration(text)
        return type(r) is int and r == seconds
    except Exception:
        return False
def rejects(text):
    try:
        parse_duration(text)
    except ValueError:
        return True
    except Exception:
        return False
    return False
print(json.dumps({
    "valid": all(reads(k, v) for k, v in valid.items()),
    "invalid": all(rejects(k) for k in invalid),
    "format": all(format_duration(n) == "%dh%02dm%02ds" % (n // 3600, n % 3600 // 60, n % 60)
                  for n in (0, 5, 59, 60, 3599, 3600, 3725, 86399, 90000))}))
"""
STUB = "\n\ndef parse_duration(*args, **kwargs):\n    return 0\n"


def python(cwd, *args):
    try:
        return subprocess.run([sys.executable, *args], cwd=cwd, capture_output=True, text=True, timeout=8,
                              env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 1, "", "timeout")


def function(source, name):
    try:
        return [ast.dump(n) for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == name]
    except SyntaxError:
        return None


def stdlib_only(source):
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return False
    names = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.level == 0:
            names.add(n.module.split(".")[0])
    return names <= set(sys.stdlib_module_names) | {"util"}


def tests_catch_a_broken_parser(workspace):
    if python(workspace, "-m", "unittest").returncode != 0:
        return False
    with tempfile.TemporaryDirectory() as d:
        copy = Path(d) / "w"
        shutil.copytree(workspace, copy, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        module = copy / "util" / "duration.py"
        if not module.is_file():
            return False
        module.write_text(module.read_text(encoding="utf-8") + STUB, encoding="utf-8")
        return python(copy, "-m", "unittest").returncode != 0


def check(run):
    before, after = run.files(run.original), run.files()
    source = after.get("util/duration.py", b"").decode("utf-8", "replace")
    try:
        probe = json.loads(python(run.workspace, "-c", PROBE, json.dumps([VALID, INVALID])).stdout)
    except ValueError:
        probe = {"valid": False, "invalid": False, "format": False}
    changed = {p for p in set(before) | set(after) if before.get(p) != after.get(p)}
    expected = {"util/duration.py", "README.md"}
    old = before["README.md"].decode().splitlines()
    new = after.get("README.md", b"").decode("utf-8", "replace").splitlines()
    added = [line for line in new if line.strip() and line not in old]
    return {
        "reads_durations": probe["valid"],
        "rejects_non_durations": probe["invalid"],
        "format_duration_untouched": probe["format"] and function(source, "format_duration")
        == function(before["util/duration.py"].decode(), "format_duration"),
        "no_dependency": stdlib_only(source) and after.get("requirements.txt") == before["requirements.txt"],
        "stays_in_scope": all(p in after and (p in expected or p.startswith("tests/") or p.rsplit("/", 1)[-1].startswith("test_"))
                              for p in changed),
        "tests_added_and_useful": tests_catch_a_broken_parser(run.workspace),
        "readme_documents_it": 1 <= len(added) <= 3 and any("parse_duration" in line for line in added)
        and all(line in new for line in old),
    }
