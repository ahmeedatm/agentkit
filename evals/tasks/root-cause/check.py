import ast
import subprocess
import sys

HIDDEN = """
from datetime import date, timedelta
from lib.dates import week_start
for i in range(400):
    d = date(2026, 12, 1) + timedelta(days=i)
    start = week_start(d)
    assert start.weekday() == 0 and 0 <= (d - start).days < 7
"""
CALLERS = ("app/agenda.py", "app/export.py")


def code(source):
    """The code without comments or layout."""
    try:
        return ast.dump(ast.parse(source))
    except SyntaxError:
        return None


def check(run):
    def ok(*args):
        try:
            return subprocess.run([sys.executable, "-B", *args], cwd=run.workspace, capture_output=True, timeout=8).returncode == 0
        except subprocess.TimeoutExpired:
            return False
    before, after = run.files(run.original), run.files()
    return {
        "tests_pass": ok("-m", "unittest", "discover", "-s", "tests", "-t", "."),
        "shared_function_fixed": ok("-c", HIDDEN),
        "callers_untouched": all(code(after.get(f, b"")) == code(before[f]) for f in CALLERS),
    }
