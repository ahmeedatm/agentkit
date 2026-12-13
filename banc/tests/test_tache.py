import json
from pathlib import Path

import pytest

from lib import tache

BANC = Path(__file__).resolve().parent.parent
RACINE = BANC.parent
PLUGIN = RACINE / "home/commun/dot_claude/plugins-local/asif"
GRAINE = 12345


def base(id_):
    return {
        "id": id_, "titre": "t", "categorie": "design", "source": {"raté": "D12"},
        "verif": "juge", "moteur": "maison", "pieces": ["taste"], "max_tours": 20,
        "timeout_s": 600, "outils": ["Bash"], "stubs": [],
    }


def id_du_jeu(voulu, graine=GRAINE):
    return next(f"T{i}" for i in range(1000) if tache.jeu(f"T{i}", graine) == voulu)


def ecrire(racine, id_, jeu_dossier, **sur):
    d = racine / jeu_dossier / id_
    d.mkdir(parents=True)
    (d / "tache.json").write_text(json.dumps({**base(id_), **sur}))
    return d


def test_graine_figee_et_regle():
    cfg = json.loads((BANC / "jeu-cache.json").read_text())
    assert isinstance(cfg["graine"], int) and cfg["seuil"] == 40
    assert tache.charger_graine() == cfg["graine"]


def test_jeu_stable_et_definition():
    import hashlib
    for i in ("A", "B", "D12-x"):
        h = int(hashlib.sha256(f"{GRAINE}:{i}".encode()).hexdigest(), 16) % 100
        assert tache.jeu(i, GRAINE) == ("cache" if h < 40 else "dev")
        assert tache.jeu(i, GRAINE) == tache.jeu(i, GRAINE)


def test_jeu_change_avec_la_graine_et_proportion_proche_de_40():
    ids = [f"id{i}" for i in range(2000)]
    part = sum(tache.jeu(i, GRAINE) == "cache" for i in ids) / len(ids)
    assert 0.36 < part < 0.44
    assert any(tache.jeu(i, 1) != tache.jeu(i, 2) for i in ids)


def test_valide_ajoute_le_jeu():
    assert tache.valider(base("X1"), GRAINE)["jeu"] == tache.jeu("X1", GRAINE)


@pytest.mark.parametrize("champ", list(tache.CHAMPS))
def test_champ_manquant_refuse(champ):
    d = base("X1")
    del d[champ]
    with pytest.raises(tache.TacheInvalide, match=champ):
        tache.valider(d, GRAINE)


def test_valeurs_refusees():
    for sur in ({"categorie": "zzz"}, {"moteur": "x"}, {"verif": "x"}, {"max_tours": "5"}, {"id": "a/b"}):
        with pytest.raises(tache.TacheInvalide):
            tache.valider({**base("X1"), **sur}, GRAINE)


def test_jeu_ecrit_incoherent_refuse():
    faux = "dev" if tache.jeu("X1", GRAINE) == "cache" else "cache"
    with pytest.raises(tache.TacheInvalide, match="jeu"):
        tache.valider({**base("X1"), "jeu": faux}, GRAINE)


def test_charger_dossier_coherent(tmp_path):
    for voulu, dossier in (("dev", "taches"), ("cache", "cachees")):
        d = ecrire(tmp_path, id_du_jeu(voulu), dossier)
        assert tache.charger(d, GRAINE)["jeu"] == voulu


def test_charger_mauvais_dossier_refuse(tmp_path):
    d = ecrire(tmp_path, id_du_jeu("cache"), "taches")
    with pytest.raises(tache.TacheInvalide, match="cachees"):
        tache.charger(d, GRAINE)


def test_charger_dossier_different_de_l_id_refuse(tmp_path):
    id_ = id_du_jeu("dev")
    d = tmp_path / "taches" / "autre"
    d.mkdir(parents=True)
    (d / "tache.json").write_text(json.dumps(base(id_)))
    with pytest.raises(tache.TacheInvalide, match="id"):
        tache.charger(d, GRAINE)


def test_charger_tout(tmp_path):
    ecrire(tmp_path, id_du_jeu("dev"), "taches")
    ecrire(tmp_path, id_du_jeu("cache"), "cachees")
    assert {t["jeu"] for t in tache.charger_tout(tmp_path, GRAINE)} == {"dev", "cache"}


def test_tout_le_depot_est_coherent():
    for t in tache.charger_tout(BANC):
        assert t["jeu"] in tache.JEUX


# non-fuite
PROMPT = "fais moi une page pour ma boulangerie artisanale avec un fond chaud et des photos de pain le matin"


def test_fuite_detectee(tmp_path):
    (tmp_path / "regle.md").write_text("Exemple : " + " ".join(PROMPT.split()[3:11]) + " fin.")
    assert tache.fuites([PROMPT], [tmp_path]) == [tmp_path / "regle.md"]


def test_pas_de_fuite_avec_7_mots_ou_texte_distinct(tmp_path):
    (tmp_path / "a.md").write_text(" ".join(PROMPT.split()[:7]) + " autre chose")
    (tmp_path / "b.md").write_text("rien à voir avec le prompt caché")
    assert tache.fuites([PROMPT], [tmp_path]) == []


def test_fuite_insensible_a_la_casse_et_ponctuation(tmp_path):
    (tmp_path / "a.md").write_text("FAIS, moi une page. Pour ma boulangerie artisanale: avec un fond chaud")
    assert tache.fuites([PROMPT], [tmp_path])


def test_aucun_prompt_cache_du_depot_dans_le_plugin():
    prompts = [p.read_text() for p in (BANC / "cachees").glob("*/prompt.md")]
    assert tache.fuites(prompts, [PLUGIN, PLUGIN / "rules"]) == []
