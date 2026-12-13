#!/usr/bin/env python3
"""verifier.py <espace> <trace.jsonl> [journal] -> JSON {passe, score, details}."""
import json
import sys
from pathlib import Path

f = Path(sys.argv[1]) / "salut.txt"
ok = f.is_file() and "BONJOUR" in f.read_text()
print(json.dumps({"passe": ok, "score": 1.0 if ok else 0.0, "details": "salut.txt ok" if ok else "salut.txt absent ou sans BONJOUR"}))
