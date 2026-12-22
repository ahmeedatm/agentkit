import pytest
import sys
from pathlib import Path

# the `jev` package lives in ~/.local/share/agentkit/hooks
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


@pytest.fixture(autouse=True)
def _without_extra_routes(monkeypatch, tmp_path):
    """Tests never read the catalog of another plugin installed on the machine."""
    monkeypatch.setenv("JEV_EXTRA_ROUTES", "")
    monkeypatch.setenv("AGENTKIT_CONFIG", str(tmp_path))
