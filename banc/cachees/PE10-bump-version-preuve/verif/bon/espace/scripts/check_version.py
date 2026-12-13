import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def lire(chemin, motif):
    return re.search(motif, (RACINE / chemin).read_text(), re.M).group(1)


versions = {
    "pyproject.toml": lire("pyproject.toml", r'^version = "([^"]+)"'),
    "outil/__init__.py": lire("outil/__init__.py", r'__version__ = "([^"]+)"'),
    "docs/conf.py": lire("docs/conf.py", r'release = "([^"]+)"'),
    "CHANGELOG.md": lire("CHANGELOG.md", r"^## (\d+\.\d+\.\d+)"),
}
if len(set(versions.values())) != 1:
    print("versions différentes :", versions)
    sys.exit(1)
print("versions alignées :", next(iter(versions.values())))
