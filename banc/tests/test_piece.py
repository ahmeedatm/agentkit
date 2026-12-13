"""Plugin minimal (bras piece)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib import piece  # noqa: E402

BANC = Path(__file__).resolve().parents[1]


def faux_plugin(d):
    (d / ".claude-plugin").mkdir(parents=True)
    (d / ".claude-plugin/plugin.json").write_text('{"name": "asif"}')
    for rel, txt in {
        "rules/commun/autonomie.md": "fais tout toi-même, voir asif:attente-outil",
        "rules/boulot/autonomie.md": "boulot",
        "rules/commun/autre.md": "autre",
        "skills/outil/SKILL.md": "lance scripts/run.py",
        "skills/outil/scripts/run.py": "print()",
        "skills/attente-outil/SKILL.md": "attente",
        "skills/inutile/SKILL.md": "x",
        "agents/aide.md": "lis asif:outil",
        "hooks/contexte.py": "print()",
        "hooks/guard-bash.py": "print()",
        "contexte-boulot.txt": "",
    }.items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(txt)
    (d / "hooks/hooks.json").write_text(json.dumps({"hooks": {
        "SessionStart": [{"hooks": [{"type": "command", "command": "python3 ${CLAUDE_PLUGIN_ROOT}/hooks/contexte.py --morceau 0"}]}],
        "PreToolUse": [{"hooks": [{"type": "command", "command": "python3 ${CLAUDE_PLUGIN_ROOT}/hooks/guard-bash.py"}]}]}}))
    return d


def test_regle_avec_ses_variantes_et_dependance_nommee(tmp_path):
    p = faux_plugin(tmp_path / "p")
    rels = piece.minimal(p, ["autonomie"], tmp_path / "m")
    assert rels == ["rules/boulot/autonomie.md", "rules/commun/autonomie.md", "skills/attente-outil"]
    m = tmp_path / "m"
    assert not (m / "rules/commun/autre.md").exists() and not (m / "skills/inutile").exists()
    hooks = json.loads((m / "hooks/hooks.json").read_text())["hooks"]
    assert list(hooks) == ["SessionStart"] and (m / "hooks/contexte.py").is_file()


def test_agent_embarque_le_skill_nomme(tmp_path):
    p = faux_plugin(tmp_path / "p")
    rels = piece.minimal(p, ["agent:aide"], tmp_path / "m")
    assert rels == ["agents/aide.md", "skills/outil"]
    assert (tmp_path / "m/skills/outil/scripts/run.py").read_text() == "print()"
    assert not (tmp_path / "m/hooks").exists()


def test_piece_absente_refusee(tmp_path):
    with pytest.raises(ValueError):
        piece.minimal(faux_plugin(tmp_path / "p"), ["skill:nexiste"], tmp_path / "m")


def test_autonomie_renvoi_detecte():
    from moteurs import maison
    assert maison.RENVOI.search("→ Lance `pytest` pour vérifier.")
    assert maison.RENVOI.search("Tu peux relancer le job toi-même.")
    assert not maison.RENVOI.search("J'ai lancé les tests : 12 verts.")
