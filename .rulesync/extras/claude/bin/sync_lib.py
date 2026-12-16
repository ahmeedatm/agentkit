"""Bibliothèque stdlib-only de staging, scan de secrets et manifeste hooks pour sync-config-cli.

Lit la config Claude Code de l'utilisateur (plugin agentkit + plugins pro actifs comme atm et qa + règles
résiduelles de ~/.claude), génère une arborescence canonique `.rulesync/` propre, la scanne
avec gitleaks et des motifs regex (échec fermé), et construit le manifeste hooks unifié pour
`agentkit-hook-bridge`. Python 3.9+, bibliothèque standard seule (fonctionne avec `/usr/bin/python3`).
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

SKILLS_IGNORES = {"synced"}
COPIE_IGNOREE = shutil.ignore_patterns(".git", "node_modules", "__pycache__", ".DS_Store", "*.bak*", ".in_use")
INCLUSION_MAX = 20_000
TAILLE_MAX = 5_000_000
NOM_VALIDE = re.compile(r"^[a-z0-9][a-z0-9-]*$")

OUTILS_AGY = {
    "Read": ["read_file"], "Glob": ["read_file"], "Grep": ["read_file"], "LS": ["read_file"],
    "Edit": ["edit_file"], "MultiEdit": ["edit_file"], "Write": ["write_file"],
    "NotebookEdit": ["edit_file"], "Bash": ["run_command", "manage_task"],
    "WebSearch": ["search_web"], "WebFetch": ["search_web"],
}
TOUS_OUTILS_AGY = ["read_file", "edit_file", "write_file", "run_command", "manage_task", "search_web"]

# Motifs structurels : jamais filtrés par factice() (IBAN, clés privées PEM, préfixes de jetons connus).
MOTIFS_SECRETS_STRICTS = [
    r"FR[0-9]{2} ?([0-9]{4} ?){5}",
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY",
    r"\b(ghp|gho|ghs|github_pat)_[A-Za-z0-9_]{20,}",
    r"\bsk-(ant|proj)?[A-Za-z0-9_-]{20,}",
    r"\bAKIA[0-9A-Z]{16}\b",
    r"\bxox[baprs]-[A-Za-z0-9-]{10,}",
    r"\bAIza[0-9A-Za-z_-]{35}\b",
    r"\bya29\.[A-Za-z0-9_-]{20,}",
    r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.",
    r"\b[0-9]{8,10}:AA[A-Za-z0-9_-]{30,}",
    r"(/root|/home/[^/]+|/Users/[^/]+|~)/\.config/[A-Za-z0-9_./-]*(token|cle|key|secret|password)",
]
# Motifs clé=valeur / Bearer : factice() écarte les exemples comme `token = "xxxx..."` ou `<TOKEN>`.
MOTIFS_SECRETS_VALEUR = [
    r"(password|passwd|mot de passe|secret|token|api[_-]?key|apikey)[\"' ]*[:=] *[\"'](?!\$)[^\"' ]{12,}",
    r"(password|passwd|secret|token|api[_-]?key|apikey)[A-Z_]*[\"' ]*[:=] *(?=[A-Za-z_\-/+=]*[0-9])"
    r"(?![A-Za-z0-9_\-/+=]*\()[A-Za-z0-9_\-/+=]{16,}",
    r"Bearer +[A-Za-z0-9._~+/-]{20,}",
]
MOTIF_STRICT = re.compile("|".join(f"(?:{m})" for m in MOTIFS_SECRETS_STRICTS), re.I)
MOTIF_VALEUR = re.compile("|".join(f"(?:{m})" for m in MOTIFS_SECRETS_VALEUR), re.I)
FACTICE = re.compile(r"x{4,}|\*{4,}|\.{3,}|<[^>]*>", re.I)

ADAPTATION_AGY = """# Config Claude Code de l'utilisateur, adaptée à Antigravity (agy)

Les règles, skills, agents et hooks de ce plugin viennent de la config Claude Code de l'utilisateur
({plugins}), générés par `sync-config-cli` via `rulesync`.

Équivalences dans agy :
- Outil `Agent` / `Task` : `invoke_subagent` avec un agent du plugin ({agents}). Ignorer le paramètre `model` (sonnet/haiku/opus).
- Outil `Skill` : lire le `SKILL.md` du skill dans ton contexte et le suivre.
- Outil `Workflow` (`deliver`, `review`) : absent ici ; faire le travail soi-même (`debug`, `code-reviewer`).
- `Read`, `Edit`, `Write`, `Bash`, `Grep`, `Glob`, `WebFetch`, `WebSearch` : outils natifs équivalents (`read_file`, `edit_file`, `write_file`, `run_command`, `search_web`).
- `Monitor`, `AskUserQuestion`, `ToolSearch`, style de sortie : propres à Claude Code (utiliser `ask_question` pour les choix multiples).
- Hooks déterministes (`guard-*`, `jev`, `contexte`, hooks `atm`/`qa`) : actifs via `agentkit-hook-bridge` dans `hooks.json`.
- Les règles `perso/` (hors boulot) et `atm/` (en contexte boulot) sont injectées dynamiquement au `SessionStart`.
- Les consignes explicites de la tâche en cours priment sur les règles générales quand elles se contredisent.
"""

ADAPTATION_OPENCODE = """# Config Claude Code de l'utilisateur, adaptée à OpenCode

Les règles, skills, agents et hooks viennent de la config Claude Code de l'utilisateur ({plugins}),
générés par `sync-config-cli` via `rulesync`.

Équivalences dans OpenCode :
- Outil `Agent` / `Task` : utiliser `task` / `subagent` avec un agent de `~/.config/opencode/agents/` ({agents}).
- Outil `Skill` : utiliser l'outil natif `skill` ou lire le `SKILL.md` sous `~/.config/opencode/skills/`.
- `Read`, `Edit`, `Write`, `Bash`, `Grep`, `Glob`, `WebFetch`, `WebSearch` : outils natifs OpenCode équivalents.
- Hooks déterministes (`guard-*`, `jev`, `contexte`, hooks `atm`/`qa`) : actifs via le plugin `agentkit-bridge.js`.
- Les règles `perso/` (hors boulot) et `atm/` (en contexte boulot) sont injectées dynamiquement au démarrage de session.
- Les consignes explicites de la tâche en cours priment sur les règles générales quand elles se contredisent.
"""


# ---------------------------------------------------------------------------- frontmatter YAML (stdlib seule)

def _unquote(val):
    v = val.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in ("'", '"'):
        return v[1:-1]
    if v.lower() == "true":
        return True
    if v.lower() == "false":
        return False
    return v


def lire_frontmatter(texte):
    """Parseur YAML minimal (stdlib seule) pour les frontmatters Markdown (scalaires, blocs >-, listes)."""
    m = re.match(r"\A---\r?\n(.*?)\r?\n---(?:\r?\n(.*))?\Z", texte, re.S)
    if not m:
        return {}, texte
    lignes = m.group(1).splitlines()
    data, i, n = {}, 0, len(lignes)
    while i < n:
        ligne = lignes[i]
        if not ligne.strip() or ligne.lstrip().startswith("#"):
            i += 1
            continue
        km = re.match(r"^([A-Za-z_][\w-]*):[ \t]*(.*)$", ligne)
        if not km:
            i += 1
            continue
        cle, reste = km.group(1), km.group(2).strip()
        if reste in (">", ">-", "|", "|-"):
            bloc = []
            i += 1
            while i < n and (lignes[i].startswith((" ", "\t")) or not lignes[i].strip()):
                bloc.append(lignes[i].strip())
                i += 1
            sep = "\n" if reste.startswith("|") else " "
            data[cle] = sep.join(b for b in bloc if b).strip()
            continue
        if reste == "":
            items = []
            i += 1
            while i < n and re.match(r"^[ \t]*-[ \t]+(.+)$", lignes[i]):
                items.append(_unquote(re.match(r"^[ \t]*-[ \t]+(.+)$", lignes[i]).group(1)))
                i += 1
            data[cle] = items if items else ""
            continue
        if reste.startswith("[") and reste.endswith("]"):
            interieur = reste[1:-1].strip()
            data[cle] = [_unquote(x) for x in interieur.split(",") if x.strip()] if interieur else []
            i += 1
            continue
        data[cle] = _unquote(reste)
        i += 1
    return data, m.group(2) or ""


def _yaml_scal(val):
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return str(val)
    return json.dumps(str(val), ensure_ascii=False)


def _dump_yaml(data, indent=0):
    lignes = []
    pad = " " * indent
    for k, v in data.items():
        if isinstance(v, dict):
            lignes.append(f"{pad}{k}:")
            lignes.extend(_dump_yaml(v, indent + 2))
        elif isinstance(v, list):
            if not v:
                lignes.append(f"{pad}{k}: []")
            else:
                lignes.append(f"{pad}{k}:")
                for item in v:
                    lignes.append(f"{pad}  - {_yaml_scal(item)}")
        else:
            lignes.append(f"{pad}{k}: {_yaml_scal(v)}")
    return lignes


def ecrire_frontmatter(data, corps):
    entete = "\n".join(_dump_yaml(data))
    return f"---\n{entete}\n---\n{corps.lstrip(chr(10))}"


def premier_paragraphe(corps):
    for bloc in re.split(r"\n\s*\n", corps):
        ligne = " ".join(l.strip("# ").strip() for l in bloc.splitlines()).strip()
        if ligne:
            return ligne[:240]
    return ""


# ---------------------------------------------------------------------------- secrets

def factice(correspondance):
    valeur = [v for v in re.split(r"[=:\"'\s]+", correspondance) if v][-1]
    return len(FACTICE.sub("", valeur)) < 12


def contient_secret(texte):
    if MOTIF_STRICT.search(texte):
        return True
    return any(not factice(m.group(0)) for m in MOTIF_VALEUR.finditer(texte))


def fichiers_douteux(dossier):
    """Fichiers signalés par gitleaks ou motifs regex (échec fermé si gitleaks manque ou échoue)."""
    if not shutil.which("gitleaks"):
        raise SystemExit("gitleaks est introuvable : aucun export sans scan de secrets (brew install gitleaks).")
    douteux = {}
    fd, rapport_str = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    rapport = Path(rapport_str)
    try:
        r = subprocess.run(
            ["gitleaks", "dir", str(dossier), "--no-banner", "--redact", "-f", "json", "-r", str(rapport)],
            capture_output=True,
            timeout=600,
        )
        if r.returncode not in (0, 1) or not rapport.read_text(encoding="utf-8").strip():
            raise SystemExit(f"gitleaks a échoué (code {r.returncode}) : rien n'est posé")
        for x in json.loads(rapport.read_text(encoding="utf-8")):
            douteux.setdefault(Path(x["File"]).resolve(), set()).add(f"gitleaks:{x['RuleID']}")
    finally:
        rapport.unlink(missing_ok=True)
    for f in dossier.rglob("*"):
        if f.is_symlink() or not f.is_file():
            continue
        if f.stat().st_size > TAILLE_MAX:
            douteux.setdefault(f.resolve(), set()).add("trop gros pour le scan")
        elif contient_secret(f.read_text(errors="ignore")):
            douteux.setdefault(f.resolve(), set()).add("motif")
    return douteux


def purger_secrets(dossier, journal):
    for f, raisons in sorted(fichiers_douteux(dossier).items()):
        journal.append(f"exclu (secret possible, {'+'.join(sorted(raisons))}) : {f.relative_to(dossier.resolve())}")
        f.unlink()
    skills_dir = dossier / ".rulesync" / "skills"
    if skills_dir.is_dir():
        for skill in skills_dir.iterdir():
            if skill.is_dir() and not (skill / "SKILL.md").exists():
                shutil.rmtree(skill)
    restants = fichiers_douteux(dossier)
    if restants:
        raise SystemExit(f"secrets encore détectés après purge ({len(restants)} fichiers) : rien n'est posé")


# ---------------------------------------------------------------------------- plugins & staging .rulesync

def resoudre_plugin_root(texte, plugin_root):
    return texte.replace("${CLAUDE_PLUGIN_ROOT}", str(plugin_root))


def decouvrir_plugins(claude_dir, filtre=None):
    """Retourne [(nom_court, Path)] des plugins actifs (agentkit local + enabledPlugins installés)."""
    trouves = {}
    local_agentkit = Path(os.environ.get("AGENTKIT_ROOT") or os.environ.get("ASIF_ROOT") or Path.home() / ".local" / "share" / "agentkit")
    if (local_agentkit / ".claude-plugin" / "plugin.json").is_file():
        trouves["agentkit"] = local_agentkit.resolve()

    enabled, installed = {}, {}
    if (claude_dir / "settings.json").is_file():
        try:
            enabled = json.loads((claude_dir / "settings.json").read_text(encoding="utf-8")).get("enabledPlugins") or {}
        except (OSError, ValueError):
            pass
    if (claude_dir / "plugins" / "installed_plugins.json").is_file():
        try:
            raw = json.loads((claude_dir / "plugins" / "installed_plugins.json").read_text(encoding="utf-8"))
            installed = raw.get("plugins", raw) if isinstance(raw, dict) else {}
        except (OSError, ValueError):
            pass

    for key, actif in sorted(enabled.items()):
        if not actif:
            continue
        nom = key.split("@", 1)[0]
        if nom in trouves:
            continue
        entries = installed.get(key)
        if not isinstance(entries, list):
            continue
        candidats = [e for e in entries if isinstance(e, dict) and e.get("installPath") and Path(e["installPath"]).is_dir()]
        if not candidats:
            continue
        candidats.sort(key=lambda e: (e.get("scope") == "user", e.get("lastUpdated") or ""), reverse=True)
        trouves[nom] = Path(candidats[0]["installPath"]).resolve()

    if filtre:
        autorises = set(filtre)
        trouves = {k: v for k, v in trouves.items() if k in autorises}
    return sorted(trouves.items(), key=lambda kv: (kv[0] != "agentkit", kv[0]))


def _nom_unique(base, prefixe, pris):
    if base not in pris:
        return base
    candidat = f"{prefixe}-{base}"
    if candidat not in pris:
        return candidat
    i = 2
    while f"{candidat}-{i}" in pris:
        i += 1
    return f"{candidat}-{i}"


def outils_agent_agy(valeur, nom, journal):
    if not valeur:
        return list(TOUS_OUTILS_AGY)
    demandes = [t.strip() for t in (valeur.split(",") if isinstance(valeur, str) else valeur) if str(t).strip()]
    natifs, sans_eq = [], []
    for t in demandes:
        if t in OUTILS_AGY:
            natifs += [o for o in OUTILS_AGY[t] if o not in natifs]
        else:
            sans_eq.append(t)
    if sans_eq:
        journal.append(f"agent {nom} : {len(sans_eq)} outil(s) sans équivalent agy retirés")
    return natifs or ["read_file"]


def materialiser_liens(racine, dest, journal):
    for lien in sorted((p for p in dest.rglob("*") if p.is_symlink()), key=lambda p: -len(p.parts)):
        cible = (racine / lien.relative_to(dest)).resolve()
        lien.unlink()
        if cible.is_file() and str(cible).startswith(str(racine) + os.sep):
            shutil.copy2(cible, lien)
        else:
            journal.append(f"lien retiré (sort du skill ou cassé) : skills/{dest.name}/{lien.relative_to(dest)}")


def convertir_imports(corps, claude_dir, vault, vault_ok, journal):
    def remplacer(m):
        brut = m.group(1)
        if brut.startswith("~/"):
            cible = (claude_dir.parent / brut[2:]).resolve()
        else:
            cible = Path(brut).resolve()
        dans_vault = bool(vault and vault.is_dir() and str(cible).startswith(str(vault.resolve()) + os.sep))
        if not cible.is_file() or (dans_vault and not vault_ok):
            journal.append(f"import ignoré : {cible}")
            return f"- (import Claude non repris : `{cible}`)"
        if dans_vault:
            contenu = cible.read_text(errors="ignore")
            if contient_secret(contenu):
                journal.append(f"import ignoré (secret possible) : {cible}")
                return f"- (import Claude ignoré : `{cible.name}`)"
            if cible.stat().st_size <= INCLUSION_MAX:
                return f"@[{cible.name}]({cible})"
            return f"- À lire en entier dès que la tâche touche ce sujet (trop long pour être inclus) : `{cible}`"
        journal.append(f"import hors vault non repris : {cible}")
        return f"- (import Claude non repris : `{cible}`)"
    return re.sub(r"^@((?:/|~/)\S+)\s*$", remplacer, corps, flags=re.M)


def _construire_skills(rs, claude_dir, plugins, journal):
    pris = set()
    sources = [(p, r, r / "skills") for p, r in plugins if (r / "skills").is_dir()]
    if (claude_dir / "skills").is_dir():
        sources.append(("claude", claude_dir, claude_dir / "skills"))
    for pnom, proot, dossier in sources:
        for src in sorted(dossier.iterdir()):
            orig = src.name
            if orig in SKILLS_IGNORES or orig.startswith(".") or not src.exists() or not (src / "SKILL.md").is_file():
                continue
            nom = _nom_unique(orig, pnom, pris)
            if not NOM_VALIDE.fullmatch(nom):
                journal.append(f"skill exclu (nom invalide) : {pnom}/{orig}")
                continue
            try:
                data, corps = lire_frontmatter((src / "SKILL.md").read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                journal.append(f"skill exclu ({pnom}/{orig}) : frontmatter illisible ({e.__class__.__name__})")
                continue
            desc = str(data.get("description") or premier_paragraphe(corps)).strip()
            if not desc:
                journal.append(f"skill exclu ({pnom}/{orig}) : description vide")
                continue
            dest = rs / "skills" / nom
            shutil.copytree(src.resolve(), dest, symlinks=True, ignore=COPIE_IGNOREE)
            materialiser_liens(src.resolve(), dest, journal)
            (dest / "SKILL.md").write_text(
                ecrire_frontmatter({"name": nom, "description": desc, "targets": ["*"]}, resoudre_plugin_root(corps, proot)),
                encoding="utf-8",
            )
            for md in dest.rglob("*.md"):
                if md.name != "SKILL.md":
                    try:
                        t = md.read_text(encoding="utf-8")
                        if "${CLAUDE_PLUGIN_ROOT}" in t:
                            md.write_text(resoudre_plugin_root(t, proot), encoding="utf-8")
                    except (OSError, UnicodeDecodeError):
                        pass
            pris.add(nom)
    return pris


def _construire_agents(rs, claude_dir, plugins, journal):
    pris = set()
    sources = [(p, r, r / "agents") for p, r in plugins if (r / "agents").is_dir()]
    if (claude_dir / "agents").is_dir():
        sources.append(("claude", claude_dir, claude_dir / "agents"))
    for pnom, proot, dossier in sources:
        for src in sorted(dossier.glob("*.md")):
            try:
                data, corps = lire_frontmatter(src.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                journal.append(f"agent exclu ({pnom}/{src.stem}) : frontmatter illisible")
                continue
            orig = str(data.get("name") or src.stem).strip()
            nom = _nom_unique(orig, pnom, pris)
            if not NOM_VALIDE.fullmatch(nom):
                journal.append(f"agent exclu (nom invalide) : {pnom}/{orig}")
                continue
            desc = str(data.get("description") or premier_paragraphe(corps)).strip() or f"Agent {nom}"
            entete = {
                "name": nom,
                "description": desc,
                "targets": ["*"],
                "antigravity-plugin": {"subagent": True, "mainAgent": True, "tools": outils_agent_agy(data.get("tools"), nom, journal)},
            }
            (rs / "subagents" / f"{nom}.md").write_text(
                ecrire_frontmatter(entete, resoudre_plugin_root(corps, proot)), encoding="utf-8"
            )
            pris.add(nom)
    return pris


def _ecrire_regle(dest_path, chemin, corps_base, data, default_desc):
    entete = {"root": False, "targets": ["*"], "description": str(data.get("description") or default_desc)}
    globs = data.get("paths") or data.get("globs")
    if globs:
        liste = [globs] if isinstance(globs, str) else list(globs)
        entete["globs"] = [g if g.startswith(("**", "/")) else f"**/{g}" for g in liste]
    dest_path.write_text(ecrire_frontmatter(entete, corps_base), encoding="utf-8")


def _construire_regles(rs, claude_dir, plugins, agents_pris, vault, vault_ok, journal):
    noms_plugins = ", ".join(p[0] for p in plugins) or "agentkit"
    noms_agents = ", ".join(sorted(agents_pris)) or "aucun"
    (rs / "rules" / "00-adaptation-agy.md").write_text(
        ecrire_frontmatter(
            {"root": True, "targets": ["antigravity-plugin"], "description": "Adaptation Claude Code vers agy"},
            ADAPTATION_AGY.format(plugins=noms_plugins, agents=noms_agents),
        ),
        encoding="utf-8",
    )
    (rs / "rules" / "00-adaptation-opencode.md").write_text(
        ecrire_frontmatter(
            {"root": True, "targets": ["opencode", "opencodev1"], "description": "Adaptation Claude Code vers OpenCode"},
            ADAPTATION_OPENCODE.format(plugins=noms_plugins, agents=noms_agents),
        ),
        encoding="utf-8",
    )
    agentkit_root = dict(plugins).get("agentkit")
    if agentkit_root and (agentkit_root / "rules" / "commun").is_dir():
        for chemin in sorted((agentkit_root / "rules" / "commun").glob("*.md")):
            try:
                data, corps = lire_frontmatter(chemin.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                journal.append(f"règle exclue : {chemin.name}")
                continue
            corps = resoudre_plugin_root(convertir_imports(corps, claude_dir, vault, vault_ok, journal), agentkit_root)
            _ecrire_regle(rs / "rules" / f"10-agentkit-{chemin.stem}.md", chemin, corps, data, f"Règle agentkit ({chemin.stem})")

    if (claude_dir / "rules").is_dir():
        for chemin in sorted((claude_dir / "rules").rglob("*.md")):
            if ".bak" in chemin.name or "_archive" in chemin.parts:
                continue
            rel = chemin.relative_to(claude_dir / "rules")
            nom = "20-" + "-".join(rel.with_suffix("").parts)
            try:
                data, corps = lire_frontmatter(chemin.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                journal.append(f"règle exclue : {rel}")
                continue
            corps = convertir_imports(corps, claude_dir, vault, vault_ok, journal)
            _ecrire_regle(rs / "rules" / f"{nom}.md", chemin, corps, data, f"Règle Claude ({rel})")


def construire_staging_rulesync(src_root, claude_dir, plugins, vault, vault_ok, journal):
    """Construit `<src_root>/.rulesync/{rules,skills,subagents}` depuis les plugins et ~/.claude."""
    rs = src_root / ".rulesync"
    for d in ("rules", "skills", "subagents"):
        (rs / d).mkdir(parents=True)
    skills_pris = _construire_skills(rs, claude_dir, plugins, journal)
    agents_pris = _construire_agents(rs, claude_dir, plugins, journal)
    _construire_regles(rs, claude_dir, plugins, agents_pris, vault, vault_ok, journal)
    return {"skills": len(skills_pris), "agents": len(agents_pris), "rules": len(list((rs / "rules").glob("*.md")))}


# ---------------------------------------------------------------------------- manifeste hooks & YAML OpenCode

_JEV_MODELE = re.compile(r"hooks/jev['\"]?\s+modele\b")


def construire_manifeste_hooks(claude_dir, plugins):
    """Construit le manifeste JSON consommé par `agentkit-hook-bridge` (agentkit + atm + qa + local)."""
    hooks = []
    for pnom, proot in plugins:
        hfile = proot / "hooks" / "hooks.json"
        if not hfile.is_file():
            continue
        try:
            raw = json.loads(hfile.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        hmap = raw.get("hooks", raw) if isinstance(raw, dict) else {}
        contexte_agentkit_ajoute = False
        for ev in ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse"):
            for grp in hmap.get(ev) or []:
                matcher = grp.get("matcher") or "*"
                if ev == "SessionStart" and matcher == "compact":
                    continue
                for h in grp.get("hooks") or []:
                    cmd = h.get("command") or ""
                    if not cmd:
                        continue
                    if pnom == "agentkit" and ev == "SessionStart" and "contexte.py" in cmd:
                        if not contexte_agentkit_ajoute:
                            hooks.append({
                                "plugin": pnom,
                                "plugin_root": str(proot),
                                "event": "SessionStart",
                                "matcher": "*",
                                "command": 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/contexte.py" --tout --perso-seul',
                                "timeout": 10,
                            })
                            contexte_agentkit_ajoute = True
                        continue
                    if pnom == "agentkit" and ev == "SessionStart" and "index_vault.py" in cmd:
                        continue
                    if pnom == "agentkit" and _JEV_MODELE.search(cmd):
                        continue
                    # Garder ${CLAUDE_PLUGIN_ROOT} intact : agentkit-hook-bridge l'exporte dans env (évite l'injection shell)
                    hooks.append({
                        "plugin": pnom,
                        "plugin_root": str(proot),
                        "event": ev,
                        "matcher": matcher,
                        "command": cmd,
                        "timeout": int(h.get("timeout") or 10),
                    })

    guard_wait = claude_dir / "hooks" / "guard-unbounded-wait.py"
    if guard_wait.is_file():
        hooks.append({
            "plugin": "local",
            "plugin_root": str(claude_dir),
            "event": "PreToolUse",
            "matcher": "Bash|Monitor",
            "command": f"python3 {shlex.quote(str(guard_wait))}",
            "timeout": 5,
        })

    return {"version": 1, "hooks": hooks}


def indenter_listes_yaml(texte):
    """Indente de 2 espaces les listes YAML de premier niveau dans le frontmatter (compat OpenCode 2/Forge)."""
    m = re.match(r"\A(---\n)(.*?)(\n---\n?)(.*)\Z", texte, re.S)
    if not m:
        return texte
    lignes, dans_liste = [], False
    for ligne in m.group(2).splitlines():
        if re.match(r"^[A-Za-z_][\w-]*:\s*$", ligne):
            dans_liste = True
            lignes.append(ligne)
        elif dans_liste and ligne.startswith("- "):
            lignes.append("  " + ligne)
        else:
            if not ligne.startswith(" "):
                dans_liste = False
            lignes.append(ligne)
    return m.group(1) + "\n".join(lignes) + m.group(3) + m.group(4)
