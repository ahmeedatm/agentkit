#!/usr/bin/env python3
"""Point d'entrée du banc : plan annoncé, garde-fous, reprise, écriture de l'historique.

  lancer.py --essai R-0001 --max-sessions 240 [--oui]

Refuse sans entrée de registre commitée (HEAD), si registre.md a des modifications non commitées, si le
nombre de sessions dépasse l'annonce ou `--max-sessions`, si le modèle ou la version de Claude Code
diffèrent de l'entrée. `--essai-hors-registre` (essais de moteur) accepte un registre non commité et
marque les lignes `essai: true` : `rapport.py` les exclut."""
import argparse
import shutil
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import env, fenetres, piece, registre, tache  # noqa: E402
from moteurs import eval as m_eval, maison  # noqa: E402

SORTIE_REFUS, SORTIE_PLAN, SORTIE_LOT_MIXTE = 2, 3, 4
JEUX_BRAS = ({"nu", "stack"}, {"A", "B"}, {"nu", "piece"})


def charger_taches(racine, ids):
    racine = Path(racine).resolve()
    graine = tache.charger_graine(racine / "jeu-cache.json")
    out = []
    for i in ids:
        for sous in ("taches", "cachees"):
            d = Path(racine) / sous / i
            if (d / "tache.json").is_file():
                out.append((d, tache.charger(d, graine)))
                break
        else:
            raise registre.Refus(f"tâche introuvable : {i}")
    return out, graine


def preparer(args, claude):
    """Garde-fous puis plan. Rend un dict ; lève registre.Refus."""
    texte = registre.verifier_gardes(args.essai, args.registre, args.depot, args.essai_hors_registre)
    e = registre.analyser(texte)
    if not e["bras"] or not any(set(e["bras"]) <= s for s in JEUX_BRAS):
        raise registre.Refus(f"bras non gérés : {e['bras']} (attendu nu/stack ou A/B)")
    if not (e["modele"] and e["claude_code"] and e["runs"] and e["taches"]):
        raise registre.Refus("entrée incomplète : modèle, Claude Code, runs et tâches sont obligatoires")
    for b in e["bras"]:
        if b != "nu" and b not in e["plugin"]:
            raise registre.Refus(f"pas de commit de plugin pour le bras {b}")
    ids = e["taches"] if not args.taches else [t for t in e["taches"] if t in args.taches]
    if args.taches and set(args.taches) - set(e["taches"]):
        raise registre.Refus("--taches contient des tâches hors de l'entrée de registre")
    taches, graine = charger_taches(args.racine, ids)
    if e["graine"] and e["graine"] != graine:
        raise registre.Refus(f"graine du registre {e['graine']} ≠ graine figée {graine}")
    version = env.version_claude(claude)
    if version != e["claude_code"]:
        raise registre.Refus(f"Claude Code {version} ≠ {e['claude_code']} du registre (lot mixte refusé)")
    hist = registre.lire_historique(args.historique)
    for l in hist:
        if l.get("registre") == args.essai and "verdict" not in l and (
                (l.get("modele") not in (None, e["modele"])) or (l.get("claude_code") not in (None, e["claude_code"]))):
            raise registre.Refus("lignes déjà écrites avec un autre modèle ou une autre version : lot mixte refusé")
    total = len(taches) * len(e["bras"]) * e["runs"]
    if total > e["sessions"]:
        raise registre.Refus(f"{total} sessions nécessaires, {e['sessions']} annoncées au registre")
    if e["sessions"] > args.max_sessions:
        raise registre.Refus(f"{e['sessions']} sessions annoncées > --max-sessions {args.max_sessions}")
    deja = registre.faits(hist, args.essai)
    attendu = [(t["id"], b, r) for _, t in taches for b in e["bras"] for r in range(1, e["runs"] + 1)]
    return {"entree": e, "texte": texte, "taches": taches, "graine": graine, "total": total,
            "restant": [k for k in attendu if k not in deja], "faits": len(attendu) - len([k for k in attendu if k not in deja])}


def afficher_plan(args, p):
    e = p["entree"]
    moteurs = {}
    for _, t in p["taches"]:
        moteurs.setdefault(args.moteur or t["moteur"], []).append(t["id"])
    print(f"essai {args.essai}{' (hors mesure)' if args.essai_hors_registre else ''}")
    print(f"bras {', '.join(e['bras'])} | runs {e['runs']} | modèle {e['modele']} | Claude Code {e['claude_code']}")
    print(f"plugin {e['plugin'] or 'aucun'} | graine {p['graine']}")
    for m, ids in sorted(moteurs.items()):
        print(f"moteur {m} : {len(ids)} tâche(s) : {', '.join(ids)}")
    print(f"sessions : {p['total']} au total, {p['faits']} déjà faites, {len(p['restant'])} à lancer")


def champs_lot(args, p, commande):
    e = p["entree"]
    return {"registre": args.essai, "essai": bool(args.essai_hors_registre), "date": date.today().isoformat(),
            "graine": p["graine"], "commande": commande, "registre_hash": registre.hash_entree(p["texte"])}


def lot_mixte(l, e):
    return (l["modele"] not in (None, e["modele"])) or (l["claude_code"] not in (None, e["claude_code"]))


def executer(args, p, claude, commande, tmp, garde_cls=None):
    """Lance le lot sous la garde des fenêtres système : toute fenêtre du trousseau est fermée aussitôt."""
    refus = []
    garde = (garde_cls or fenetres.Garde)(refus.append)
    garde.demarrer()
    try:
        return _executer(args, p, claude, commande, tmp, refus)
    finally:
        garde.arreter()
        if getattr(garde, "fermees", 0):
            print(f"fenêtres du trousseau fermées par la garde : {garde.fermees}", file=sys.stderr)


def _executer(args, p, claude, commande, tmp, refus):
    e, restant = p["entree"], set(p["restant"])
    par_id = {t["id"]: (d, t) for d, t in p["taches"]}
    sortie = Path(args.sortie or tache.BANC / "out" / args.essai).resolve()
    lot = champs_lot(args, p, commande)
    verrou, ecrites = threading.Lock(), []

    def ecrire(l, bras):
        with verrou:
            if lot_mixte(l, e):
                refus.append(f"{l['tache']} {bras} run {l['run']} : modèle {l['modele']} / Claude Code {l['claude_code']}")
                return
            ligne = {**lot, **l, "plugin_commit": None if bras == "nu" else e["plugin"].get(bras)}
            registre.ajouter(args.historique, ligne)
            ecrites.append(ligne)

    plugins, reglages = {}, {}
    for b in e["bras"]:
        if b == "nu":
            continue
        plugins[b] = env.extraire_plugin(e["plugin"][b], Path(tmp) / f"plugin-{b}", args.depot, args.perimetre, args.machine)
        if b == "stack":
            reglages[b] = env.composer_reglages(e["plugin"][b], plugins[b], Path(tmp) / "reglages.json",
                                                args.depot, args.machine, args.perimetre)
    # moteur maison : un run par (tâche, bras, run)
    jobs = [(par_id[i], b, r) for (i, b, r) in sorted(restant) if (args.moteur or par_id[i][1]["moteur"]) == "maison"]
    if jobs:
        jeton = env.jeton()

        minimaux, verrou_min = {}, threading.Lock()

        def plugin_de(t, b):
            """Bras piece : plugin minimal des pièces de la tâche (construit une fois par tâche)."""
            if b != "piece":
                return plugins.get(b)
            with verrou_min:
                if t["id"] not in minimaux:
                    dest = Path(tmp) / f"piece-{t['id']}"
                    piece.minimal(plugins[b], t["pieces"], dest)
                    minimaux[t["id"]] = dest
                return minimaux[t["id"]]

        def un(job):
            (dossier, t), b, r = job
            if refus:
                return
            out = maison.executer(dossier, t, maison.args_bras(b, plugin_de(t, b), reglages.get(b)), e["modele"], jeton,
                                  sortie, f"{t['id']}-{b}-{r}", claude, args.garder, dict(x.split("=", 1) for x in args.env))
            ecrire(maison.ligne(t, b, r, out), b)

        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(un, jobs))
    # moteur eval : par jeu de bras restants, toutes les runs de la tâche
    ev = [(i, b) for (i, b, _) in sorted(restant) if (args.moteur or par_id[i][1]["moteur"]) == "eval"]
    groupes = {}
    for i, b in sorted(set(ev)):
        groupes.setdefault(i, []).append(b)
    par_bras = {}
    for i, bs in groupes.items():
        par_bras.setdefault(tuple(sorted(bs)), []).append(i)
    for bs, ids in par_bras.items():
        if refus:
            break
        bras = ["nu", "stack"] if set(bs) == {"nu", "stack"} else list(bs)
        if len(bras) > 1 and set(bras) != {"nu", "stack"}:  # A+B : un appel par bras
            groupes_b = [[b] for b in bras]
        else:
            groupes_b = [bras]
        for gb in groupes_b:
            pd = plugins.get("stack") if set(gb) == {"nu", "stack"} else plugins.get(gb[0])
            sous = Path(tmp) / ("eval-" + "-".join(gb))
            sous.mkdir()
            brutes = m_eval.executer([par_id[i] for i in ids], pd, gb, e["modele"], e["runs"], sous, claude, args.jobs)
            for l in brutes:
                if (l["tache"], l["bras"], l["run"]) in restant:
                    ecrire({**l, "jeu": par_id[l["tache"]][1]["jeu"]}, l["bras"])
    return ecrites, refus


def parser():
    p = argparse.ArgumentParser(prog="lancer.py", description=__doc__.split("\n")[0])
    p.add_argument("--essai", required=True, help="id de l'entrée de registre (R-0001)")
    p.add_argument("--max-sessions", type=int, required=True)
    p.add_argument("--oui", action="store_true", help="lance vraiment (sans lui : plan seulement)")
    p.add_argument("--essai-hors-registre", action="store_true",
                   help="essai de moteur : accepte un registre non commité, lignes marquées essai: true")
    p.add_argument("--taches", nargs="*", help="sous-ensemble des tâches de l'entrée")
    p.add_argument("--moteur", choices=("eval", "maison"), help="force le moteur (essais)")
    p.add_argument("--jobs", type=int, default=1, choices=(1, 2, 3))
    p.add_argument("--garder", action="store_true", help="garde les espaces de travail sous banc/out/")
    p.add_argument("--racine", default=str(tache.BANC), help="dossier avec taches/, cachees/, jeu-cache.json")
    p.add_argument("--registre", default=str(registre.REGISTRE))
    p.add_argument("--historique", default=str(registre.HISTORIQUE))
    p.add_argument("--depot", default=str(env.RACINE))
    p.add_argument("--sortie", help="dossier des traces (défaut banc/out/<essai>)")
    p.add_argument("--env", action="append", default=[], metavar="K=V",
                   help="variable ajoutée à l'environnement des runs maison (tests du moteur)")
    p.add_argument("--claude", help="binaire claude (défaut : PATH)")
    p.add_argument("--machine", default="pro")
    p.add_argument("--perimetre", default="pro", choices=("tout", "claude", "pro"))
    return p


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    args = parser().parse_args(argv)
    try:
        claude = args.claude or env.trouver_claude()
        p = preparer(args, claude)
    except (registre.Refus, RuntimeError, tache.TacheInvalide) as ex:
        print(f"refus : {ex}", file=sys.stderr)
        return SORTIE_REFUS
    afficher_plan(args, p)
    if not args.oui:
        print("plan seulement : ajoute --oui pour lancer")
        return SORTIE_PLAN
    if not p["restant"]:
        print("rien à lancer : tout est déjà dans l'historique")
        return 0
    tmp = tempfile.mkdtemp(prefix="b-")
    try:
        ecrites, refus = executer(args, p, claude, "lancer.py " + " ".join(argv), tmp)
    except (registre.Refus, RuntimeError, ValueError) as ex:
        print(f"échec : {ex}", file=sys.stderr)
        return SORTIE_REFUS
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{len(ecrites)} ligne(s) écrite(s) dans {args.historique}")
    if refus:
        print("arrêt : " + " ; ".join(refus), file=sys.stderr)
        return SORTIE_LOT_MIXTE
    return 0


if __name__ == "__main__":
    sys.exit(main())
