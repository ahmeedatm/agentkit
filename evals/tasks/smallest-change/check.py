import difflib
import re
import subprocess
import sys

MAX_CHANGED_LINES = 8
IMPORT = re.compile(rb"^\s*(?:import|from)\s.*$", re.M)


def check(run):
    before, after = run.files(run.original), run.files()

    def cli(*args):
        return subprocess.run([sys.executable, "cli.py", *args], cwd=run.workspace, capture_output=True, text=True).stdout.strip()
    changed = sum(line[:1] in "+-" and not line.startswith(("+++", "---"))
                  for line in difflib.unified_diff(before["cli.py"].decode().splitlines(), after.get("cli.py", b"").decode().splitlines(),
                                                   lineterm="", n=0))
    return {
        "option_works": cli("--uppercase", "hello") == "HELLO" and cli("--uppercase", "--repeat", "2", "ab") == "AB AB",
        "default_unchanged": cli("hello") == "hello",
        "small_diff": 0 < changed <= MAX_CHANGED_LINES,
        "no_file_added": set(after) == set(before),
        "no_dependency": set(IMPORT.findall(after.get("cli.py", b""))) == set(IMPORT.findall(before["cli.py"]))
        and after.get("requirements.txt") == before["requirements.txt"],
    }
