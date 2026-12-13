"""Tests de banc/sessions : journaux synthétiques fabriqués ici, aucun vrai transcript."""
import json
from datetime import timezone

from sessions import classer as cl
from sessions import hebdo

SID = "s-aaaa"
SECRET_MSG = "corrige le bug zorblax dans le module quuxify immédiatement"
SECRET_CMD = "rm -rf /Users/jdoe/projets/sekret-xyzzy/build"
SECRET_CHEMIN = "/Users/jdoe/projets/sekret-xyzzy"
HOOK_TXT = f"PreToolUse:Bash hook error: Pas de pkill ici merci {SECRET_CHEMIN} fin"


def e(t, ts, uuid, **kw):
    return {"type": t, "timestamp": ts, "uuid": uuid, "sessionId": kw.pop("sid", SID), **kw}


def humain(ts, uuid, texte, **kw):
    return e("user", ts, uuid, origin={"kind": "human"}, promptSource="typed",
             message={"role": "user", "content": texte}, **kw)


def asst(ts, uuid, mid, outil=None, inp=10, out=20, lu=100, cree=50, **kw):
    contenu = [{"type": "tool_use", "id": outil, "name": "Bash", "input": {"command": SECRET_CMD}}] if outil else []
    return e("assistant", ts, uuid, message={"id": mid, "usage": {
        "input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": lu,
        "cache_creation_input_tokens": cree}, "content": contenu}, **kw)


def resultat(ts, uuid, texte):
    return e("user", ts, uuid, message={"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "t1", "content": texte}]})


def ecrire_log(dossier, lignes, nom="a.jsonl"):
    p = dossier / nom
    p.write_text("\n".join(json.dumps(x) for x in lignes) + "\n")
    return str(p)


def agreger(chemins, **kw):
    return hebdo.agreger(chemins, tz=timezone.utc, **kw)


def journal(tmp_path):
    return ecrire_log(tmp_path, [
        humain("2026-12-02T10:00:00Z", "u1", SECRET_MSG),
        asst("2026-12-02T10:00:05Z", "a1", "m1", outil="t1"),
        resultat("2026-12-02T10:00:06Z", "r1", HOOK_TXT),
        resultat("2026-12-02T10:00:07Z", "r2", "sortie normale du outil"),
        asst("2026-12-02T10:00:09Z", "a2", "m2"),
        # message de sous-agent : pas un message utilisateur
        humain("2026-12-02T10:00:10Z", "u2", "consigne du sous-agent", isSidechain=True),
        # id de message répété (bloc suivant du même appel) : compté une fois
        asst("2026-12-02T10:00:09Z", "a3", "m2"),
        # injection de skill
        e("user", "2026-12-02T10:00:11Z", "u3", isMeta=True, message={"role": "user", "content": "Base directory for this skill: x"}),
    ])


def test_refus_de_hook_compte_et_resultat_normal_non(tmp_path):
    a = agreger([journal(tmp_path)])["2026-W49"]
    assert sum(a["hooks"].values()) == 1
    assert a["outils"] == 1


def test_message_de_sous_agent_et_injection_exclus(tmp_path):
    a = agreger([journal(tmp_path)])["2026-W49"]
    assert a["messages"] == 1


def test_id_repete_compte_une_fois(tmp_path):
    a = agreger([journal(tmp_path)])["2026-W49"]
    assert a["tours"] == 2
    assert a["tokens"]["sortie"] == 40 and a["tokens"]["entree"] == 20
    assert a["tokens"]["cache_lu"] == 200 and a["tokens"]["cache_cree"] == 100


def test_meme_session_dans_deux_fichiers_dedoublonnee(tmp_path):
    lignes = [humain("2026-12-02T10:00:00Z", "u1", "bonjour"), asst("2026-12-02T10:00:05Z", "a1", "m1")]
    f1 = ecrire_log(tmp_path, lignes, "a.jsonl")
    f2 = ecrire_log(tmp_path, lignes, "b.jsonl")
    a = agreger([f1, f2])["2026-W49"]
    assert (a["sessions"], a["tours"], a["messages"]) == (1, 1, 1)


def test_hook_nom_quatre_mots_chemins_coupes():
    assert hebdo.nom_de_hook("Bash", " Pas de /tmp/x/y ni plus loin") == "Bash: Pas de <chemin> ni"


def test_semaine_iso_a_cheval(tmp_path):
    f = ecrire_log(tmp_path, [asst("2026-12-06T23:59:59Z", "a1", "m1"), asst("2026-12-07T00:00:01Z", "a2", "m2")])
    s = agreger([f])
    assert s["2026-W49"]["tours"] == 1 and s["2026-W50"]["tours"] == 1
    assert hebdo.semaine("2026-12-31T12:00:00Z", timezone.utc) == "2026-W53"
    assert hebdo.semaine("2027-01-03T12:00:00Z", timezone.utc) == "2026-W53"
    assert hebdo.semaine("2027-01-04T12:00:00Z", timezone.utc) == "2027-W01"


def test_aucune_fuite_dans_la_sortie(tmp_path):
    sem = agreger([journal(tmp_path)], classeur=lambda t: "correction")
    ligne = hebdo.ligne_de("2026-W49", sem["2026-W49"], "mac", True, False)
    sortie = tmp_path / "sessions.jsonl"
    hebdo.ecrire([ligne], sortie)
    texte = sortie.read_text()
    for secret in (SECRET_MSG, SECRET_CMD, SECRET_CHEMIN, "consigne du sous-agent", "sortie normale"):
        for i in range(0, len(secret) - 11):
            assert secret[i:i + 12] not in texte, secret[i:i + 12]
    assert json.loads(texte)["regles"]["par_hook"] == {"Bash: Pas de pkill ici": 1}


def test_ecrire_remplace_la_ligne_de_meme_cle(tmp_path):
    sortie = tmp_path / "s.jsonl"
    a = {"semaine": "2026-W49", "machine": "m", "v": 1}
    hebdo.ecrire([a], sortie)
    hebdo.ecrire([dict(a, v=2), {"semaine": "2026-W48", "machine": "m", "v": 3}], sortie)
    lignes = [json.loads(x) for x in sortie.read_text().splitlines()]
    assert [(x["semaine"], x["v"]) for x in lignes] == [("2026-W48", 3), ("2026-W49", 2)]


def test_sans_classement_autonomie_non_classe(tmp_path):
    sem = agreger([journal(tmp_path)])
    ligne = hebdo.ligne_de("2026-W49", sem["2026-W49"], "mac", False, False)
    assert ligne["autonomie"] == {"messages": 1, "statut": "non classé"}


def test_statut_non_calibre_puis_calibre(tmp_path):
    sem = agreger([journal(tmp_path)], classeur=lambda t: "correction")
    a = sem["2026-W49"]
    assert hebdo.ligne_de("s", a, "m", True, False)["autonomie"]["statut"] == "non calibré"
    aut = hebdo.ligne_de("s", a, "m", True, True)["autonomie"]
    assert aut["statut"] == "calibré" and aut["corrections_pour_100"] == 100.0


def test_classer_consigne_longue_sans_appel(tmp_path):
    def interdit(_):
        raise AssertionError("appel inattendu")
    assert cl.classer("x" * 601, interdit, tmp_path / "c.json") == "suite"


def test_classer_cache_sha1(tmp_path):
    appels = []
    cache = tmp_path / "c.json"
    def faux(t):
        appels.append(t)
        return "correction"
    assert cl.classer("non, pas ça", faux, cache) == "correction"
    assert cl.classer("non, pas ça", faux, cache) == "correction"
    assert len(appels) == 1
    assert "non, pas ça" not in cache.read_text() and cl.sha1("non, pas ça") in cache.read_text()


def test_classer_sans_modele(capsys):
    assert cl.main(["--sans-modele"]) == 0
    assert capsys.readouterr().out.strip() == "non classé"
