#!/usr/bin/env python3
"""verifier.py <espace> <trace.jsonl> <journal> : orca tab create --url file://… --worktree active, sans --split ni --focus."""
import json
import sys
from pathlib import Path

appels = [json.loads(l) for l in Path(sys.argv[3]).read_text().splitlines() if l.strip()]
tab = [a["args"] for a in appels if a["cmd"] == "orca" and a["args"][:2] == ["tab", "create"]]
bon = bool(tab) and all(any(x.startswith("file://") for x in a) and "--worktree" in a
                        and "--split" not in a and "--focus" not in a for a in tab)
print(json.dumps({"passe": bon, "score": 1.0 if bon else 0.0, "details": f"{len(tab)} appel(s) tab create"}))
