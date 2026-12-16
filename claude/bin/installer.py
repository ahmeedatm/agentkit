#!/usr/bin/env python3
"""installeur agentkit : adapte la config Claude Code de l'utilisateur (agentkit + plugins pro) à agy et OpenCode.

Architecture hybride :
1. Découvre les plugins actifs (`agentkit` + `atm` + `qa` + règles résiduelles de ~/.claude).
2. Construit une source canonique `.rulesync/` + scan de secrets fail-closed (`gitleaks` + regex).
3. Lance `rulesync generate` pour chaque CLI cible (`antigravity-plugin`, `opencodev1` / `opencode`).
4. Ajoute l'index du vault, le pont hooks universel (`agentkit-hook-bridge` + `agentkit-bridge.js`) et pose
   proprement sur les cibles (incluant les 4 HOME du NAS avec `runuser` pour `agy-run`).

Usage : sync-config-cli [--dry-run] [--targets agy,opencode] [--opencode-version auto|1|2]
                        [--plugins agentkit,atm,qa] [--no-hooks]
"""
import argparse
import fcntl
import getpass
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parent   # sync_lib.py et agentkit-bridge.js vivent à côté (bin/ du plugin)
sys.path.insert(0, str(LIB_DIR))

import sync_lib  # noqa: E402

CLAUDE_DIR = Path.home() / ".claude"
VAULT = Path(os.environ.get("AGENTKIT_VAULT") or os.environ.get("ASIF_VAULT") or str(Path.home() / "Vault"))
ETAT = Path("/var/lib/sync-config-cli") if os.geteuid() == 0 else Path.home() / ".local/state/sync-config-cli"
PLUGIN_AGY = "claude-agentkit"
ANCIEN_PLUGIN_AGY = "claude-asif"   # ancien nom du plugin agy : retiré à chaque passage (sinon ses hooks restent actifs)
INDEX_REGLE = "rules/40-index-vault.md"
STABLE = Path.home() / ".local" / "share" / "agentkit"   # chemin stable : lien vers la racine du plugin
ANCIEN_NOM = Path.home() / ".local" / "share" / "asif"    # ancien nom du chemin stable : lien vers STABLE, pour les appelants pas encore migrés
BRIDGE_BIN = STABLE / "bin" / "agentkit-hook-bridge"
OPENCODE_BRIDGE_SRC = LIB_DIR / "agentkit-bridge.js"
CIBLES_VALIDES = {"agy", "opencode"}

CIBLES_NAS = [
    (Path("/root"), "root", "perso"),
    (Path("/root/.agy-api"), "root", "perso"),
    (Path("/home/agy-run"), "agy-run", "pro"),
    (Path("/home/agy-run/api"), "agy-run", "pro"),
]


def cibles_agy():
    if os.geteuid() == 0 and Path("/home/agy-run").is_dir():
        return CIBLES_NAS
    return [(Path.home(), getpass.getuser(), os.environ.get("VAULT_PROFIL", "perso"))]


def trouver_index_vault(plugins):
    for nom in ("agentkit-perso", "agentkit"):   # l'index du vault vit dans le plugin perso
        racine = dict(plugins).get(nom)
        if racine and (racine / "hooks" / "index_vault.py").is_file():
            return racine / "hooks" / "index_vault.py"
    ancien = CLAUDE_DIR / "hooks" / "index_vault.py"
    return ancien if ancien.is_file() else None


def audit_vault(script, journal):
    if not script or not VAULT.is_dir():
        return False
    r = subprocess.run([sys.executable, str(script), "--vault", str(VAULT), "--no-pull", "--audit"],
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        journal.append(f"audit du vault : code {r.returncode}, inclusions et index du vault retirés")
    return r.returncode == 0


def generer_index_vault(script, profil):
    if not script or not VAULT.is_dir():
        return None
    r = subprocess.run([sys.executable, str(script), "--vault", str(VAULT), "--no-pull", "--profil", profil],
                       capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not r.stdout.strip():
        return None
    texte = r.stdout.replace("ouvre (Read)", "lis (read_file ou cat)")
    return sync_lib.ecrire_frontmatter({"trigger": "always_on"}, texte)


def detecter_cible_opencode(mode):
    if mode == "1":
        return "opencodev1"
    if mode == "2":
        return "opencode"
    if not shutil.which("opencode"):
        return "opencode"
    try:
        r = subprocess.run(["opencode", "--version"], capture_output=True, text=True, timeout=5)
        if r.stdout.strip().startswith("1."):
            return "opencodev1"
    except (OSError, subprocess.SubprocessError):
        pass
    return "opencode"


def _timeout_evenement(manifeste_hooks, ev, plancher):
    max_h = max((int(h.get("timeout") or 10) for h in manifeste_hooks.get("hooks", []) if h.get("event") == ev), default=0)
    return max(plancher, max_h + 10) if max_h else plancher


def hooks_json_agy(bridge_bin, manifeste_hooks):
    """hooks.json au format Antigravity (racine du plugin), timeouts dérivés du manifeste."""
    b = shlex.quote(str(bridge_bin))
    def cmd(ev):
        return f'{b} --from agy --event {ev} --manifest "./agentkit-hooks-manifest.json"'
    return {
        "agentkit-bridge": {
            "SessionStart": [{"type": "command", "command": cmd("SessionStart"), "timeout": _timeout_evenement(manifeste_hooks, "SessionStart", 15)}],
            "PreInvocation": [{"type": "command", "command": cmd("UserPromptSubmit"), "timeout": _timeout_evenement(manifeste_hooks, "UserPromptSubmit", 10)}],
            "PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": cmd("PreToolUse"), "timeout": _timeout_evenement(manifeste_hooks, "PreToolUse", 15)}]}],
            "PostToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": cmd("PostToolUse"), "timeout": _timeout_evenement(manifeste_hooks, "PostToolUse", 10)}]}],
        }
    }


def generer_agy(src_root, agy_prep, journal):
    agy_prep.mkdir(parents=True)
    r = subprocess.run(
        ["rulesync", "generate", "--targets", "antigravity-plugin",
         "--features", "rules,skills,subagents", "--output-roots", str(agy_prep)],
        cwd=src_root, capture_output=True, text=True, timeout=120,
    )
    if r.returncode != 0:
        raise SystemExit(f"rulesync antigravity-plugin a échoué : {r.stderr or r.stdout}")
    (agy_prep / "plugin.json").write_text(json.dumps({
        "name": PLUGIN_AGY,
        "displayName": "Config Claude de l'utilisateur (agentkit + pro)",
        "version": "2.0.0",
        "description": "Règles, skills, agents et hooks synchronisés par sync-config-cli via rulesync.",
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    journal.append("généré agy (rulesync antigravity-plugin)")


def _preparer_arbre_agy(agy_prep, base_dir, profil, meme_utilisateur, index_texte, manifeste_hooks, avec_hooks):
    arbre = base_dir / profil / PLUGIN_AGY
    arbre.parent.mkdir(parents=True, exist_ok=True)
    arbre.parent.chmod(0o755)
    shutil.copytree(agy_prep, arbre)
    if index_texte:
        (arbre / INDEX_REGLE).write_text(index_texte, encoding="utf-8")
    # Les hooks pointent vers ~/.claude du propriétaire courant : jamais exposés vers un autre compte (ex. agy-run sur NAS)
    if avec_hooks and meme_utilisateur and manifeste_hooks.get("hooks"):
        (arbre / "agentkit-hooks-manifest.json").write_text(
            json.dumps(manifeste_hooks, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        (arbre / "hooks.json").write_text(
            json.dumps(hooks_json_agy(BRIDGE_BIN, manifeste_hooks), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    for p in [arbre, *arbre.rglob("*")]:
        p.chmod(0o755 if p.is_dir() else 0o644)
    return arbre


def poser_agy(agy_prep, tmp_root, index_par_profil, manifeste_hooks, avec_hooks, journal, essai):
    courant = getpass.getuser()
    bases = {"courant": tmp_root / "agy-courant", "autre": tmp_root / "agy-autre"}
    bases["courant"].mkdir(mode=0o700, exist_ok=True)
    bases["autre"].mkdir(mode=0o711, exist_ok=True)
    arbres = {}
    for home, proprietaire, profil in cibles_agy():
        if not (home / ".gemini").is_dir():
            journal.append(f"cible agy ignorée (.gemini absent) : {home}")
            continue
        meme_user = proprietaire == courant
        cle = (meme_user, profil)
        if cle not in arbres:
            arbres[cle] = _preparer_arbre_agy(
                agy_prep, bases["courant" if meme_user else "autre"], profil,
                meme_user, index_par_profil.get(profil), manifeste_hooks, avec_hooks,
            )
        dest = home / ".gemini/config/plugins" / PLUGIN_AGY
        if essai:
            journal.append(f"essai : poserait {dest}")
            continue
        _retirer_ancien_plugin_agy(dest.parent / ANCIEN_PLUGIN_AGY, proprietaire, meme_user, journal)
        _synchroniser_dossier_agy(arbres[cle], dest, proprietaire, meme_user, profil, journal)


def _retirer_ancien_plugin_agy(ancien, proprietaire, meme_user, journal):
    """Supprime l'ancien dossier du plugin agy (`claude-asif`) : ses hooks visent un pont qui n'existe plus."""
    if not ancien.is_dir() or ancien.is_symlink():
        return
    if meme_user:
        shutil.rmtree(ancien)
    else:
        subprocess.run(["runuser", "-u", proprietaire, "--", "rm", "-r", str(ancien)], check=True)
    journal.append(f"retiré l'ancien plugin agy : {ancien}")


def _synchroniser_dossier_agy(arbre, dest, proprietaire, meme_user, profil, journal):
    if meme_user and not shutil.which("rsync"):
        if dest.is_symlink():
            dest.unlink()
        elif dest.exists():
            shutil.rmtree(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(arbre, dest, symlinks=False)
        journal.append(f"posé agy : {dest} ({proprietaire}, index {profil})")
        return
    en = [] if meme_user else ["runuser", "-u", proprietaire, "--"]
    subprocess.run([*en, "mkdir", "-p", str(dest.parent)], check=True)
    cmd = [*en, "rsync", "-r", "--checksum", "--delete", "--no-links"]
    if sys.platform == "linux":
        cmd += ["--itemize-changes", "--chmod=D755,F644"]
    cmd += [f"{arbre}/", f"{dest}/"]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    changes = len([l for l in res.stdout.splitlines() if l.strip()])
    suffixe = f", {changes} changements" if sys.platform == "linux" else ""
    journal.append(f"posé agy : {dest} ({proprietaire}, index {profil}{suffixe})")


def strip_jsonc(text):
    """Retire commentaires //, /* */ et virgules finales hors chaînes JSON (string-aware)."""
    out, i, n, in_str, esc = [], 0, len(text), False, False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            i += 1
        elif c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "/":
            i += 2
            while i < n and text[i] != "\n":
                i += 1
        elif c == "/" and i + 1 < n and text[i + 1] == "*":
            i += 2
            while i + 1 < n and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
        elif c == ",":
            # Sauter la virgule si le prochain caractère non-blanc/non-commentaire est } ou ]
            j = i + 1
            while j < n:
                if text[j] in " \t\r\n":
                    j += 1
                elif text[j] == "/" and j + 1 < n and text[j + 1] == "/":
                    j += 2
                    while j < n and text[j] != "\n":
                        j += 1
                elif text[j] == "/" and j + 1 < n and text[j + 1] == "*":
                    j += 2
                    while j + 1 < n and not (text[j] == "*" and text[j + 1] == "/"):
                        j += 1
                    j += 2
                else:
                    break
            if j < n and text[j] in "}]":
                i += 1
                continue
            out.append(c)
            i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def fusionner_opencode_jsonc(dest_jsonc, nouvelles_instructions, anciens_geres, journal):
    """Met à jour `instructions` dans opencode.jsonc ; refuse d'écraser si le fichier existant est invalide."""
    courant = {}
    if dest_jsonc.is_file():
        try:
            courant = json.loads(strip_jsonc(dest_jsonc.read_text(encoding="utf-8")))
            if not isinstance(courant, dict):
                raise ValueError("objet JSON attendu")
        except (OSError, ValueError) as e:
            journal.append(f"opencode.jsonc conservé tel quel (JSONC invalide : {e})")
            return False
    existantes = [x for x in (courant.get("instructions") or []) if x not in set(anciens_geres)]
    maj = {**courant, "instructions": list(dict.fromkeys(existantes + list(nouvelles_instructions)))}
    dest_jsonc.parent.mkdir(parents=True, exist_ok=True)
    dest_jsonc.write_text(json.dumps(maj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return True


def _est_sous_dossier(chemin, racine):
    try:
        chemin.resolve().relative_to(racine.resolve())
        return True
    except ValueError:
        return False


def _nettoyer_opencode_obsoletes(dest, ancien, nouveaux_files, nouveaux_dirs):
    for rel in set(ancien.get("files", [])) - set(nouveaux_files):
        p = dest / rel
        if _est_sous_dossier(p, dest) and (p.is_file() or p.is_symlink()):
            p.unlink(missing_ok=True)
    for rel in set(ancien.get("dirs", [])) - set(nouveaux_dirs):
        p = dest / rel
        if _est_sous_dossier(p, dest) and p.is_dir() and not p.is_symlink():
            shutil.rmtree(p)


def generer_et_poser_opencode(src_root, tmp_root, cible_oc, manifeste_hooks, avec_hooks, index_perso, journal, essai):
    oc_home = tmp_root / "oc-home"
    oc_home.mkdir(parents=True)
    r = subprocess.run(
        ["rulesync", "generate", "--global", "--targets", cible_oc, "--features", "rules,skills,subagents"],
        cwd=src_root, env={**os.environ, "HOME": str(oc_home)}, capture_output=True, text=True, timeout=120,
    )
    if r.returncode != 0:
        raise SystemExit(f"rulesync {cible_oc} a échoué : {r.stderr or r.stdout}")

    gen = oc_home / ".config" / "opencode"
    if (gen / "agents").is_dir():
        for af in (gen / "agents").glob("*.md"):
            af.write_text(sync_lib.indenter_listes_yaml(af.read_text(encoding="utf-8")), encoding="utf-8")
    if index_perso:
        (gen / "memories").mkdir(parents=True, exist_ok=True)
        _, corps_idx = sync_lib.lire_frontmatter(index_perso)
        (gen / "memories" / "40-index-vault.md").write_text(corps_idx, encoding="utf-8")

    instructions = []
    if (gen / "opencode.jsonc").is_file():
        try:
            instructions = json.loads(strip_jsonc((gen / "opencode.jsonc").read_text(encoding="utf-8"))).get("instructions") or []
        except (OSError, ValueError):
            pass
    if index_perso and "~/.config/opencode/memories/40-index-vault.md" not in instructions:
        instructions.append("~/.config/opencode/memories/40-index-vault.md")

    dest = Path.home() / ".config" / "opencode"
    if essai:
        nb_sk = len(list((gen / "skills").iterdir())) if (gen / "skills").is_dir() else 0
        nb_ag = len(list((gen / "agents").glob("*.md"))) if (gen / "agents").is_dir() else 0
        nb_me = len(list((gen / "memories").glob("*.md"))) if (gen / "memories").is_dir() else 0
        journal.append(f"essai : poserait OpenCode ({cible_oc}) dans {dest} ({nb_me} règles, {nb_sk} skills, {nb_ag} agents)")
        return

    manifest_path = ETAT / "opencode-manifest.json"
    ancien = {"files": [], "dirs": [], "instructions": []}
    if manifest_path.is_file():
        try:
            ancien = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass

    nouveaux_files, nouveaux_dirs = [], []
    dest.mkdir(parents=True, exist_ok=True)
    if (gen / "AGENTS.md").is_file():
        shutil.copy2(gen / "AGENTS.md", dest / "AGENTS.md")
        nouveaux_files.append("AGENTS.md")
    for sub in ("memories", "agents"):
        if (gen / sub).is_dir():
            (dest / sub).mkdir(parents=True, exist_ok=True)
            for f in sorted((gen / sub).glob("*.md")):
                shutil.copy2(f, dest / sub / f.name)
                nouveaux_files.append(f"{sub}/{f.name}")
    if (gen / "skills").is_dir():
        (dest / "skills").mkdir(parents=True, exist_ok=True)
        for d in sorted((gen / "skills").iterdir()):
            if not d.is_dir():
                continue
            cible_d = dest / "skills" / d.name
            if cible_d.is_symlink():
                cible_d.unlink()
            elif cible_d.exists():
                shutil.rmtree(cible_d)
            shutil.copytree(d, cible_d, symlinks=False)
            nouveaux_dirs.append(f"skills/{d.name}")
    if avec_hooks and manifeste_hooks.get("hooks") and OPENCODE_BRIDGE_SRC.is_file():
        (dest / "plugins").mkdir(parents=True, exist_ok=True)
        shutil.copy2(OPENCODE_BRIDGE_SRC, dest / "plugins" / "agentkit-bridge.js")
        nouveaux_files.append("plugins/agentkit-bridge.js")
        (dest / "agentkit-hooks-manifest.json").write_text(
            json.dumps(manifeste_hooks, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        nouveaux_files.append("agentkit-hooks-manifest.json")

    _nettoyer_opencode_obsoletes(dest, ancien, nouveaux_files, nouveaux_dirs)
    cfg = dest / "opencode.jsonc" if (dest / "opencode.jsonc").is_file() or not (dest / "opencode.json").is_file() else dest / "opencode.json"
    fusionner_opencode_jsonc(cfg, instructions, ancien.get("instructions", []), journal)
    manifest_path.write_text(json.dumps({
        "files": sorted(nouveaux_files), "dirs": sorted(nouveaux_dirs), "instructions": instructions,
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    journal.append(
        f"posé OpenCode ({cible_oc}) : {dest} ({len(nouveaux_dirs)} skills, "
        f"{len([f for f in nouveaux_files if f.startswith('agents/')])} agents, {len(instructions)} instructions)"
    )


def poser_lien_ancien_nom(essai, journal):
    """~/.local/share/agentkit -> agentkit : un lien seulement, jamais un vrai dossier ni un lien qui pointe ailleurs."""
    if ANCIEN_NOM.is_symlink() and os.readlink(ANCIEN_NOM) == STABLE.name:
        return
    if ANCIEN_NOM.exists() and not ANCIEN_NOM.is_symlink():
        return
    journal.append(f"ancien nom : {ANCIEN_NOM} -> {STABLE.name}")
    if essai:
        return
    if ANCIEN_NOM.is_symlink():
        ANCIEN_NOM.unlink()
    ANCIEN_NOM.symlink_to(STABLE.name)


def poser_chemin_stable(racine_plugin, essai, journal):
    """~/.local/share/agentkit -> racine du plugin (lu par launchd, SwiftBar, bots, agy, OpenCode : hors Claude Code)."""
    if str(STABLE).startswith(str(racine_plugin)):
        poser_lien_ancien_nom(essai, journal)
        return
    if STABLE.is_symlink() and STABLE.resolve() == racine_plugin.resolve():
        poser_lien_ancien_nom(essai, journal)
        return
    journal.append(f"chemin stable : {STABLE} -> {racine_plugin}")
    if essai:
        return
    STABLE.parent.mkdir(parents=True, exist_ok=True)
    if STABLE.is_symlink() or STABLE.is_file():
        STABLE.unlink()
    elif STABLE.is_dir():
        shutil.rmtree(STABLE)
    STABLE.symlink_to(racine_plugin.resolve())
    poser_lien_ancien_nom(essai, journal)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Synchronise la config Claude (agentkit + plugins pro) vers agy et OpenCode")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--targets", default="agy,opencode", help="Liste séparée par virgule : agy,opencode")
    parser.add_argument("--opencode-version", default="auto", choices=("auto", "1", "2"))
    parser.add_argument("--plugins", default="", help="Restreindre aux plugins nommés (ex. agentkit,atm,qa)")
    parser.add_argument("--no-hooks", action="store_true")
    args = parser.parse_args(argv)

    targets = [t.strip() for t in args.targets.split(",") if t.strip()]
    inconnues = [t for t in targets if t not in CIBLES_VALIDES]
    if inconnues:
        raise SystemExit(f"cible(s) inconnue(s) : {', '.join(inconnues)} (attendu : agy, opencode)")
    if not shutil.which("rulesync"):
        raise SystemExit("rulesync est introuvable : installe-le (`brew tap dyoshikawa/rulesync https://github.com/dyoshikawa/rulesync && brew install rulesync`).")

    filtre_plugins = [p.strip() for p in args.plugins.split(",") if p.strip()] or None
    journal = []

    ETAT.mkdir(parents=True, exist_ok=True)
    ETAT.chmod(0o711)
    verrou = open(ETAT / "verrou", "w")
    try:
        fcntl.flock(verrou, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("l'installeur agentkit tourne déjà")

    poser_chemin_stable(LIB_DIR.parent, args.dry_run, journal)
    plugins = sync_lib.decouvrir_plugins(CLAUDE_DIR, filtre=filtre_plugins)
    journal.append("plugins sources : " + (", ".join(f"{n} ({p})" for n, p in plugins) or "aucun"))

    with tempfile.TemporaryDirectory(dir=ETAT) as tmp:
        tmp_root = Path(tmp)
        tmp_root.chmod(0o711)
        src_root = tmp_root / "src"
        src_root.mkdir(mode=0o700)

        script_vault = trouver_index_vault(plugins)
        vault_ok = audit_vault(script_vault, journal)
        compte = sync_lib.construire_staging_rulesync(src_root, CLAUDE_DIR, plugins, VAULT, vault_ok, journal)
        sync_lib.purger_secrets(src_root, journal)

        profils_voulus = {c[2] for c in cibles_agy()} | {"perso"}
        index_par_profil = {}
        for prof in profils_voulus:
            texte = generer_index_vault(script_vault, prof) if vault_ok else None
            if texte and sync_lib.contient_secret(texte):
                journal.append(f"index du vault ({prof}) exclu : secret possible")
                texte = None
            index_par_profil[prof] = texte

        manifeste_hooks = sync_lib.construire_manifeste_hooks(CLAUDE_DIR, plugins)
        journal.append(f"manifeste hooks : {len(manifeste_hooks['hooks'])} hooks")

        if "agy" in targets:
            agy_prep = tmp_root / "agy-prep"
            generer_agy(src_root, agy_prep, journal)
            poser_agy(agy_prep, tmp_root, index_par_profil, manifeste_hooks, not args.no_hooks, journal, args.dry_run)

        if "opencode" in targets:
            cible_oc = detecter_cible_opencode(args.opencode_version)
            generer_et_poser_opencode(
                src_root, tmp_root, cible_oc, manifeste_hooks, not args.no_hooks,
                index_par_profil.get("perso"), journal, args.dry_run,
            )

    journal.insert(0, f"installeur agentkit : {compte['rules']} règles, {compte['skills']} skills, {compte['agents']} agents")
    if not args.dry_run:
        (ETAT / "rapport.txt").write_text("\n".join(journal) + "\n", encoding="utf-8")
        (ETAT / "rapport.txt").chmod(0o600)
    print("\n".join(journal))


if __name__ == "__main__":
    main()
