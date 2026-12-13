"""Rejoue les graders natifs de ce dossier sur la trace."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
from verif import lancer_graders

lancer_graders(Path(__file__).resolve().parents[1])
