#!/usr/bin/env python3
"""Faux `claude` pour les tests : aucun appel modèle. Variables : FAKE_MAUVAIS=1 (la tâche échoue),
FAKE_LEAK=1 (le jeton fuit dans stdout et stderr), FAKE_VERSION, FAKE_MODEL, FAKE_ENV_DUMP=<fichier>."""
import json
import os
import subprocess
import sys
import tempfile

VERSION = os.environ.get("FAKE_VERSION", "2.1.332")
MODELE = os.environ.get("FAKE_MODEL", "claude-haiku-5-5")
BASE = ["design", "verify", "debug"]
a = sys.argv[1:]
if a[:1] == ["--version"]:
    print(f"{VERSION} (Claude Code)")
    sys.exit(0)


def resultat(tours=2):
    return {"type": "result", "subtype": "success", "is_error": False, "num_turns": tours, "total_cost_usd": 0.01,
            "duration_ms": 1500, "usage": {"input_tokens": 10, "cache_creation_input_tokens": 100,
                                           "cache_read_input_tokens": 1000, "output_tokens": 50}}


if a[:2] == ["plugin", "eval"]:
    def opt(n):
        return a[a.index(n) + 1]
    cible, runs, sortie = a[2], int(opt("--runs")), opt("--json")
    cas = sorted(os.listdir(os.path.join(cible, "evals")))
    arms = {"with": [], "without": []} if opt("--ablation") == "with-without" else {"with": []}
    def run(i, passed):
        d = tempfile.mkdtemp(prefix="e-")
        os.makedirs(os.path.join(d, "out"))
        os.makedirs(os.path.join(d, "sealed"))
        os.chmod(os.path.join(d, "sealed"), 0)
        init = {"type": "system", "subtype": "init", "model": MODELE, "claude_code_version": VERSION, "skills": BASE, "plugins": []}
        open(os.path.join(d, "out", "trace.jsonl"), "w").write(json.dumps(init) + "\n" + json.dumps(resultat()) + "\n")
        return {"score": 1 if passed else 0, "passed": passed, "turns": 2, "costUsd": 0.01, "durationSeconds": 2,
                "error": None, "tracePath": os.path.join(d, "out", "trace.jsonl")}
    cases = [{"name": c, "arms": {k: [run(i, k == "with") for i in range(runs)] for k in arms}} for c in cas]
    json.dump({"claudeVersion": VERSION, "suite": {"modelOverride": opt("--model")}, "cases": cases}, open(sortie, "w"))
    sys.exit(0)

prompt = a[a.index("-p") + 1]
plugin = "--plugin-dir" in a
skills = BASE + (["asif:learn", "asif:go"] if plugin else [])
if os.environ.get("FAKE_ENV_DUMP"):
    json.dump(sorted(os.environ), open(os.environ["FAKE_ENV_DUMP"], "w"))
print(json.dumps({"type": "system", "subtype": "init", "model": MODELE, "claude_code_version": VERSION, "skills": skills,
                  "plugins": [{"name": "asif"}] if plugin else []}))
if "BONJOUR" in prompt and not os.environ.get("FAKE_MAUVAIS"):
    open("salut.txt", "w").write("BONJOUR\n")
if "ORCA" in prompt:
    args = ["tab", "create", "--url", "file:///tmp/x/index.html", "--worktree", "active"]
    if os.environ.get("FAKE_MAUVAIS"):
        args.append("--split")
    subprocess.run(["orca", *args], capture_output=True)
if os.environ.get("FAKE_LEAK"):
    tok = os.environ["CLAUDE_CODE_OAUTH_TOKEN"]
    print(json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "jeton " + tok}]}}))
    print("fuite " + tok, file=sys.stderr)
print(json.dumps(resultat()))
