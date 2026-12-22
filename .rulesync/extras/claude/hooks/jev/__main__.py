import sys
from pathlib import Path

sys.path[0] = str(Path(__file__).resolve().parent.parent)  # run as a folder: `jev` is imported from hooks/

from jev.cli import main  # noqa: E402

if __name__ == "__main__":
    try:
        code, output = main(sys.argv[1:], sys.stdin.buffer.read().decode("utf-8", errors="replace"))
    except Exception:
        code, output = 0, ""
    if output:
        sys.stdout.write(output + "\n")
    sys.exit(code)
