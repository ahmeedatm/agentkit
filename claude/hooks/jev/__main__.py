import sys
from pathlib import Path

sys.path[0] = str(Path(__file__).resolve().parent.parent)  # lancé comme un dossier : `jev` s'importe depuis hooks/

from jev.cli import main  # noqa: E402

if __name__ == "__main__":
    try:
        code, sortie = main(sys.argv[1:], sys.stdin.buffer.read().decode("utf-8", errors="replace"))
    except Exception:
        code, sortie = 0, ""
    if sortie:
        sys.stdout.write(sortie + "\n")
    sys.exit(code)
