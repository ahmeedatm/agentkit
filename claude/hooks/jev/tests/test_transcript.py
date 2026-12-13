import json

from jev.transcript import dernier_message


def ecrire(chemin, *entrees):
    chemin.write_text("\n".join(json.dumps(e) for e in entrees) + "\n")


def user(contenu, **extra):
    return {"type": "user", "message": {"role": "user", "content": contenu}, **extra}


def test_contenu_texte(tmp_path):
    ecrire(tmp_path / "t.jsonl", user("fais ceci"))
    assert dernier_message(tmp_path / "t.jsonl") == "fais ceci"


def test_blocs_de_texte(tmp_path):
    ecrire(tmp_path / "t.jsonl", user([{"type": "text", "text": "un"}, {"type": "text", "text": "deux"}]))
    assert dernier_message(tmp_path / "t.jsonl") == "un\ndeux"


def test_le_dernier_message_gagne_et_les_resultats_d_outils_sont_ignores(tmp_path):
    ecrire(tmp_path / "t.jsonl",
           user("premier"), {"type": "assistant", "message": {"content": []}},
           user("second"),
           user([{"type": "tool_result", "tool_use_id": "x", "content": "sortie"}]))
    assert dernier_message(tmp_path / "t.jsonl") == "second"


def test_ignore_meta_et_sous_agents(tmp_path):
    ecrire(tmp_path / "t.jsonl", user("vrai"), user("meta", isMeta=True), user("lateral", isSidechain=True))
    assert dernier_message(tmp_path / "t.jsonl") == "vrai"


def test_fichier_absent_ou_sans_message(tmp_path):
    assert dernier_message(tmp_path / "rien.jsonl") == ""
    assert dernier_message(None) == ""
    ecrire(tmp_path / "t.jsonl", {"type": "system"})
    assert dernier_message(tmp_path / "t.jsonl") == ""


def test_ligne_abimee_ignoree(tmp_path):
    (tmp_path / "t.jsonl").write_text(json.dumps(user("ok")) + "\n{pas du json\n")
    assert dernier_message(tmp_path / "t.jsonl") == "ok"


def test_ne_lit_que_la_fin_d_un_gros_fichier(tmp_path):
    gros = [user("tout au début")] + [{"type": "attachment", "x": "y" * 200}] * 200 + [user("récent")]
    ecrire(tmp_path / "t.jsonl", *gros)
    assert dernier_message(tmp_path / "t.jsonl", fenetre=10_000) == "récent"
    ecrire(tmp_path / "t.jsonl", *([user("tout au début")] + [{"type": "attachment", "x": "y" * 200}] * 200))
    assert dernier_message(tmp_path / "t.jsonl", fenetre=10_000) == ""
