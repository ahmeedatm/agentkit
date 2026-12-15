import pytest
import sys
from pathlib import Path

# le paquet `jev` vit dans ~/.local/share/agentkit/hooks
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


@pytest.fixture(autouse=True)
def _sans_portes_supplementaires(monkeypatch):
    """Les tests ne lisent jamais le catalogue d'un autre plugin installé sur la machine."""
    monkeypatch.setenv("JEV_PORTES_SUPPLEMENTS", "")
