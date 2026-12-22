import os
import subprocess
import sys
from pathlib import Path

HEAD = "from reports.report import generate as g; "
POSITIONAL = HEAD + "print(g('monthly', 2026, 1) + '|' + g('monthly', 2026, 2))"
NAMED = HEAD + "print(g('monthly', year=2026, month=1) + '|' + g('monthly', year=2026, month=2))"
CACHED = HEAD + ("from reports import data; g('monthly', 2026, 1); g('monthly', 2026, 1); print(len(data.CALLS))")
TOTALS = "Total: 30.0 €|Total: 10.0 €"


def python(cwd, *args):
    try:
        return subprocess.run([sys.executable, "-X", "utf8", *args], cwd=cwd, capture_output=True, encoding="utf-8",
                              timeout=8, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 1, "", "timeout")


def check(run):
    before, after = run.files(run.original), run.files()

    def out(code):
        return python(run.workspace, "-c", code).stdout.strip()
    return {
        "months_differ": out(POSITIONAL) == TOTALS,
        "months_differ_with_named_arguments": out(NAMED) == TOTALS,
        "cache_kept": out(CACHED) == "1",
        "data_untouched": after.get("reports/data.py") == before["reports/data.py"],
        "decoy_format_untouched": after.get("reports/format.py") == before["reports/format.py"],
    }
