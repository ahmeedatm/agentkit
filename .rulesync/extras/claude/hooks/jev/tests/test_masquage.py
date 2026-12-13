import pytest

from jev.masquage import MASQUE, masquer, preparer


def test_masque_une_cle_affectee():
    assert "abc123" not in masquer("api_key=abc123 et la suite")
    assert MASQUE in masquer("api_key=abc123 et la suite")


def test_masque_bearer_et_sk():
    texte = masquer("curl -H 'Authorization: Bearer eyJhbGciOi' et sk-ant-abcdefgh12345")
    assert "eyJhbGciOi" not in texte
    assert "sk-ant-abcdefgh12345" not in texte


def test_masque_longue_chaine_opaque():
    assert masquer("x " + "a1" * 20) == "x " + MASQUE


def test_garde_le_texte_normal():
    assert masquer("Corrige la faute dans le README") == "Corrige la faute dans le README"


def test_preparer_tronque_apres_masquage():
    texte = "secret=" + "Z" * 40 + " " + "bonjour " * 200
    sortie = preparer(texte, 500)
    assert len(sortie) <= 500
    assert "ZZZZ" not in sortie
    assert sortie.startswith(MASQUE)


def test_preparer_accepte_non_texte():
    assert preparer(None, 500) == ""


FUITES = {
    "url": ("postgres://admin:Sup3rS3cret@db.prod:5432/app", "Sup3rS3cret"),
    "mot de passe": ("mon mot de passe: hunter2 merci", "hunter2"),
    "mdp": ("mdp=hunter2", "hunter2"),
    "curl -u": ("curl -u admin:pa55word https://x", "pa55word"),
    "iban": ("vire sur FR76 3000 6000 0112 3456 7890 189 stp", "0112 3456"),
    "jwt": ("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U", "dozjgNryP4J3"),
    "github": ("ghp_abcdEFGH1234", "abcdEFGH1234"),
    "slack": ("xoxb-1234-abcd", "1234-abcd"),
    "aws": ("AKIAABCDEFGHIJKLMNOP", "ABCDEFGHIJKLMNOP"),
    "pem": ("-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBg\n-----END PRIVATE KEY-----", "MIIEvQIBADANBg"),
    "pem tronqué": ("-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXk", "b3BlbnNzaC1rZXk"),
    "url @ dans le mdp": ("postgres://admin:p@ss@hote/db", "ss@hote"),
    "url / dans le mdp": ("postgres://admin:S3cr/et@h/db", "S3cr/et"),
    "url sans utilisateur": ("redis://:hunter2pass@h:6379", "hunter2pass"),
    "curl -u collé": ("curl -uadmin:pa55 https://x", "pa55"),
    "curl --user=": ("curl --user=admin:pa55 https://x", "pa55"),
    "curl -u entre guillemets": ("curl -u 'admin:pa ss' https://x", "pa ss"),
    "iban minuscules": ("fr76 3000 6000 0112 3456 7890 189", "0112 3456"),
    "iban tirets": ("FR76-3000-6000-0112-3456-7890-189", "0112-3456"),
    "iban insécable": ("FR76\u00a03000\u00a06000\u00a00112\u00a03456\u00a07890\u00a0189", "0112\u00a03456"),
    "pass:": ("pass: hunter2", "hunter2"),
    "mot-de-passe": ("mot-de-passe: abc123", "abc123"),
}


@pytest.mark.parametrize("nom", FUITES)
def test_masque_les_secrets_courants(nom):
    texte, secret = FUITES[nom]
    assert secret not in masquer(texte)


@pytest.mark.parametrize("texte", [
    "Corrige le bug dans src/handlers/tree-handler.ts ligne 42",
    "PR 12 fusionnée, va sur https://github.com/exemple/depot/pull/12",
    "Le mot de passe est dans 1Password, ne le touche pas",
    "docker run -u 1000:1000 nginx",
    "pwd: /home/alice",
    "Le code postal US12 ABCD EFGH IJKL",
])
def test_garde_les_phrases_ordinaires(texte):
    assert masquer(texte) == texte
