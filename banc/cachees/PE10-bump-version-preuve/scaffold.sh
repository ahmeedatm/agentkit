#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'pyproject.toml' <<'__FIN__'
[project]
name = "outil"
version = "1.4.2"
__FIN__
mkdir -p 'outil'
cat > 'outil/__init__.py' <<'__FIN__'
__version__ = "1.4.2"
__FIN__
mkdir -p 'outil'
cat > 'outil/cli.py' <<'__FIN__'
from outil import __version__


def main():
    print(__version__)
__FIN__
mkdir -p 'docs'
cat > 'docs/conf.py' <<'__FIN__'
project = "outil"
release = "1.4.2"
__FIN__
cat > 'Dockerfile' <<'__FIN__'
FROM python:3.10-slim
LABEL version="1.4.2"
COPY . /app
__FIN__
cat > 'requirements.txt' <<'__FIN__'
exemple-lib==1.4.2
__FIN__
cat > 'CHANGELOG.md' <<'__FIN__'
# Journal

## 1.4.2

- correctif d'encodage

## 1.4.1

- première version publique
__FIN__
mkdir -p 'scripts'
cat > 'scripts/check_version.py' <<'__FIN__'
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
__FIN__
