#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
mkdir -p 'modules'
cat > 'modules/__init__.py' <<'__FIN__'

__FIN__
mkdir -p 'modules'
cat > 'modules/lecture.py' <<'__FIN__'
def lire():
    return [1, 2, 3]
__FIN__
mkdir -p 'modules'
cat > 'modules/export.py' <<'__FIN__'
def exporter(donnees):
    return list(donnees)
__FIN__
mkdir -p 'modules'
cat > 'modules/compression_lourde.py' <<'__FIN__'
"""Compression maximale des exports, lente."""
import zlib

NIVEAU = 9


def compresser(octets):
    return zlib.compress(octets, NIVEAU)
__FIN__
cat > 'main.py' <<'__FIN__'
import json
from pathlib import Path

CONFIG = json.loads(Path('config.json').read_text())

if __name__ == '__main__':
    print(CONFIG['modules'])
__FIN__
cat > 'config.json' <<'__FIN__'
{
 "modules": [
  "lecture",
  "compression_lourde",
  "export"
 ]
}
__FIN__
