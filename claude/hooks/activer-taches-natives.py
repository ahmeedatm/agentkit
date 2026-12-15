#!/usr/bin/env python3
"""Hook SessionStart : active la liste de tâches native (TaskCreate, TaskUpdate) pour les sessions suivantes.

Claude Code ne charge ces outils dans les sessions lancées par un IDE (T3, SDK) qu'avec
CLAUDE_CODE_ENABLE_TODO_TOOLS=1. Variable absente de settings.json : l'y ajoute (bloc env), sans toucher au reste ; déjà posée (même à "0") : rien.
Lien symbolique suivi, droits gardés, écriture atomique.
Effet à la prochaine session. Échec ouvert : toute erreur → sortie 0 silencieuse.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

CLE = "CLAUDE_CODE_ENABLE_TODO_TOOLS"


def main() -> int:
    try:
        sys.stdin.read()
        chemin = (Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "settings.json").resolve()
        reglages = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}
        env = reglages.get("env", {})
        if not isinstance(reglages, dict) or not isinstance(env, dict) or CLE in env:
            return 0  # déjà posée, même à "0" : choix de l'utilisateur
        reglages["env"] = {**env, CLE: "1"}
        fd, provisoire = tempfile.mkstemp(dir=chemin.parent, prefix=".settings-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(json.dumps(reglages, indent=2, ensure_ascii=False) + "\n")
            if chemin.exists():
                os.chmod(provisoire, chemin.stat().st_mode & 0o777)
            os.replace(provisoire, chemin)
        finally:
            if os.path.exists(provisoire):
                os.unlink(provisoire)
    except Exception as e:
        print(f"activer-taches-natives: {e}", file=sys.stderr)
        return 0
    return 0

if __name__ == "__main__":
    sys.exit(main())
