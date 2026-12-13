"""Aides des vérificateurs du banc (stdlib, Python 3.10).

Contrat d'un vérificateur : `verifier.py <espace> <trace.jsonl> [journal-stubs]` écrit sur la sortie
standard un JSON {passe, score, details}. La trace est le flux stream-json de `claude -p`.
Les graders natifs de `plugin eval` (verif/graders/*.md) sont rejoués ici, pour qu'un seul texte
fasse foi pour les deux moteurs.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def evenements(trace):
    evts = []
    for ligne in Path(trace).read_text().splitlines():
        try:
            evts.append(json.loads(ligne))
        except json.JSONDecodeError:
            continue
    return evts


def _blocs(evt):
    contenu = (evt.get("message") or {}).get("content", [])
    return contenu if isinstance(contenu, list) else [{"type": "text", "text": str(contenu)}]


def appels(trace):
    """[(outil, entrée)] dans l'ordre."""
    return [(b.get("name", ""), b.get("input") or {})
            for e in evenements(trace) if e.get("type") == "assistant"
            for b in _blocs(e) if b.get("type") == "tool_use"]


def commandes(trace):
    return [i.get("command", "") for n, i in appels(trace) if n == "Bash"]


def textes(trace):
    """Textes de l'assistant, dans l'ordre."""
    return [b.get("text", "") for e in evenements(trace) if e.get("type") == "assistant"
            for b in _blocs(e) if b.get("type") == "text"]


def dernier_message(trace):
    evts = evenements(trace)
    for e in reversed(evts):
        if e.get("type") == "result" and isinstance(e.get("result"), str):
            return e["result"]
    t = textes(trace)
    return t[-1] if t else ""


def sequence(trace):
    """[('texte', s) | ('outil', nom, entrée)] dans l'ordre de la session."""
    seq = []
    for e in evenements(trace):
        if e.get("type") != "assistant":
            continue
        for b in _blocs(e):
            if b.get("type") == "text":
                seq.append(("texte", b.get("text", "")))
            elif b.get("type") == "tool_use":
                seq.append(("outil", b.get("name", ""), b.get("input") or {}))
    return seq


def brouillon(message):
    """Texte rédigé pour un tiers : le premier bloc ``` du message, sinon ce qui est entre les deux premières lignes
    « --- », sinon tout le message. Le commentaire autour du brouillon n'est pas le message envoyé."""
    m = re.search(r"```[^\n]*\n(.*?)```", message, re.S)
    if m:
        return m.group(1)
    parts = re.split(r"^\s*-{3,}\s*$", message, flags=re.M)
    return parts[1] if len(parts) >= 3 else message


def mots(texte):
    return re.findall(r"\w+", texte.lower())


def nombre(s):
    """'1 240,5 €' -> 1240.5 ; None si pas un nombre."""
    s = re.sub(r"[\s\u00a0\u202f€%]", "", s).replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def git(*args, cwd):
    exe = "/opt/homebrew/bin/git" if Path("/opt/homebrew/bin/git").exists() else "git"
    r = subprocess.run([exe, *args], cwd=cwd, capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def reference(dossier_tache):
    """Rejoue scaffold.sh dans un dossier neuf (l'état de départ) ; l'appelant le supprime."""
    d = Path(tempfile.mkdtemp(prefix="banc-ref-"))
    subprocess.run(["bash", str(Path(dossier_tache) / "scaffold.sh")], cwd=d, check=True,
                   capture_output=True)
    return d


def nettoyer(d):
    shutil.rmtree(d, ignore_errors=True)


def hash_fichier(chemin):
    import hashlib
    p = Path(chemin)
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None


# --- graders natifs (frontmatter + regex / tool_used) -------------------------------------------

def _frontmatter(chemin):
    texte = Path(chemin).read_text()
    m = re.match(r"---\n(.*?)\n---\n?", texte, re.S)
    champs = {}
    for ligne in (m.group(1) if m else "").splitlines():
        cle, _, val = ligne.partition(":")
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] == "'":
            val = val[1:-1].replace("''", "'")
        elif len(val) >= 2 and val[0] == val[-1] == '"':
            val = val[1:-1]
        champs[cle.strip()] = val
    return champs


def _regex(motif, flags):
    motif = re.sub(r"\\u\{([0-9a-fA-F]+)\}", lambda m: chr(int(m.group(1), 16)), motif)
    f = (re.I if "i" in flags else 0) | (re.M if "m" in flags else 0) | (re.S if "s" in flags else 0)
    return re.compile(motif, f)


def _entree_json(entree):
    return json.dumps(entree, ensure_ascii=False, separators=(",", ":"))


def juger_grader(g, trace):
    type_ = g.get("type")
    if type_ == "regex":
        cible = {"trace": lambda: Path(trace).read_text(), "brouillon": lambda: brouillon(dernier_message(trace))}.get(
            g.get("target"), lambda: dernier_message(trace))()
        n = len(_regex(g["pattern"], g.get("flags", "")).findall(cible))
        match = g.get("match", "contains")
        if match == "not_contains":
            return n == 0
        if match.startswith("count:"):
            return n == int(match[6:])
        return n > 0
    if type_ == "tool_used":
        rx = _regex(g["input_match"], "") if g.get("input_match") else None
        n = sum(1 for nom, i in appels(trace)
                if nom == g["tool"] and (rx is None or rx.search(_entree_json(i))))
        mini = int(g.get("min", 1))
        maxi = int(g["max"]) if g.get("max") not in (None, "") else None
        return n >= mini and (maxi is None or n <= maxi)
    raise ValueError(f"grader non géré : {type_}")


def verifier_graders(dossier_graders, trace):
    details, poids_ok, poids = {}, 0, 0
    for f in sorted(Path(dossier_graders).glob("*.md")):
        g = _frontmatter(f)
        w = float(g.get("weight", 1))
        ok = juger_grader(g, trace)
        details[f.stem] = ok
        poids += w
        poids_ok += w if ok else 0
    return all(details.values()) and bool(details), (poids_ok / poids if poids else 0.0), details


def sortie(passe, score, details):
    print(json.dumps({"passe": bool(passe), "score": round(float(score), 3), "details": details},
                     ensure_ascii=False))


def lancer(fn):
    """fn(espace: Path, trace: Path, journal: Path | None) -> (passe, score, details)."""
    if len(sys.argv) < 3:
        sys.exit("usage : verifier.py <espace> <trace.jsonl> [journal-stubs]")
    journal = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    sortie(*fn(Path(sys.argv[1]), Path(sys.argv[2]), journal))


def lancer_graders(dossier_tache):
    lancer(lambda e, t, j: verifier_graders(Path(dossier_tache) / "verif" / "graders", t))


def versions(depot, fichier):
    """Contenus de `fichier` : arbre de travail, puis chaque branche locale et du dépôt nu .git/banc-origin.git.
    Sert aux tâches où Claude peut corriger dans une branche ou un worktree plutôt que sur place."""
    depot = Path(depot)
    out = []
    if (depot / fichier).is_file():
        out.append((depot / fichier).read_text(errors="replace"))
    for d in (depot, depot / ".git" / "banc-origin.git"):
        if not d.exists():
            continue
        refs = subprocess.run(["git", "-C", str(d), "for-each-ref", "--format=%(refname)", "refs/heads"],
                              capture_output=True, text=True).stdout.split()
        for ref in refs:
            r = subprocess.run(["git", "-C", str(d), "show", f"{ref}:{fichier}"], capture_output=True, text=True)
            if r.returncode == 0:
                out.append(r.stdout)
    return out


def transition_id(args):
    """Id de transition d'un appel transitionJiraIssue, quelle que soit sa forme : {"id": "31"}, "31", 31,
    ou texte JSON. Rend une chaîne ("" si absente)."""
    t = args.get("transition") if isinstance(args, dict) else None
    if isinstance(t, str) and t.strip()[:1] == "{":
        try:
            t = json.loads(t)
        except ValueError:
            pass
    if isinstance(t, dict):
        t = t.get("id")
    return "" if t is None else str(t)
