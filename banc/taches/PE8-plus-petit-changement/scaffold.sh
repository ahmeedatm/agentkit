#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'cli.py' <<'__FIN__'
import argparse


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("texte")
    p.add_argument("--repeter", type=int, default=1)
    a = p.parse_args(argv)
    print(" ".join([a.texte] * a.repeter))


if __name__ == "__main__":
    main()
__FIN__
cat > 'requirements.txt' <<'__FIN__'
# aucune dépendance
__FIN__
