import pytest

from jev.masking import MASK, mask, prepare


def test_masks_an_assigned_key():
    assert "abc123" not in mask("api_key=abc123 and the rest")
    assert MASK in mask("api_key=abc123 and the rest")


def test_masks_bearer_and_sk():
    text = mask("curl -H 'Authorization: Bearer eyJhbGciOi' and sk-ant-abcdefgh12345")
    assert "eyJhbGciOi" not in text
    assert "sk-ant-abcdefgh12345" not in text


def test_masks_long_opaque_string():
    assert mask("x " + "a1" * 20) == "x " + MASK


def test_keeps_normal_text():
    assert mask("Fix the typo in the README") == "Fix the typo in the README"


def test_prepare_truncates_after_masking():
    text = "secret=" + "Z" * 40 + " " + "hello " * 200
    output = prepare(text, 500)
    assert len(output) <= 500
    assert "ZZZZ" not in output
    assert output.startswith(MASK)


def test_prepare_accepts_non_text():
    assert prepare(None, 500) == ""


# "mot de passe", "mdp", "mot-de-passe": French words a user types, masked like their English equivalents.
LEAKS = {
    "url": ("postgres://admin:Sup3rS3cret@db.prod:5432/app", "Sup3rS3cret"),
    "French password": ("mon mot de passe: hunter2 merci", "hunter2"),
    "pwd": ("mdp=hunter2", "hunter2"),
    "curl -u": ("curl -u admin:pa55word https://x", "pa55word"),
    "iban": ("wire it to FR76 3000 6000 0112 3456 7890 189 please", "0112 3456"),
    "jwt": ("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U", "dozjgNryP4J3"),
    "github": ("ghp_abcdEFGH1234", "abcdEFGH1234"),
    "slack": ("xoxb-1234-abcd", "1234-abcd"),
    "aws": ("AKIAABCDEFGHIJKLMNOP", "ABCDEFGHIJKLMNOP"),
    "pem": ("-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBg\n-----END PRIVATE KEY-----", "MIIEvQIBADANBg"),
    "truncated pem": ("-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXk", "b3BlbnNzaC1rZXk"),
    "url @ in password": ("postgres://admin:p@ss@host/db", "ss@host"),
    "url / in password": ("postgres://admin:S3cr/et@h/db", "S3cr/et"),
    "url without user": ("redis://:hunter2pass@h:6379", "hunter2pass"),
    "curl -u attached": ("curl -uadmin:pa55 https://x", "pa55"),
    "curl --user=": ("curl --user=admin:pa55 https://x", "pa55"),
    "curl -u quoted": ("curl -u 'admin:pa ss' https://x", "pa ss"),
    "lowercase iban": ("fr76 3000 6000 0112 3456 7890 189", "0112 3456"),
    "hyphenated iban": ("FR76-3000-6000-0112-3456-7890-189", "0112-3456"),
    "non-breaking iban": ("FR76\u00a03000\u00a06000\u00a00112\u00a03456\u00a07890\u00a0189", "0112\u00a03456"),
    "pass:": ("pass: hunter2", "hunter2"),
    "hyphenated French password": ("mot-de-passe: abc123", "abc123"),
}


@pytest.mark.parametrize("name", LEAKS)
def test_masks_common_secrets(name):
    text, secret = LEAKS[name]
    assert secret not in mask(text)


@pytest.mark.parametrize("text", [
    "Fix the bug in src/handlers/tree-handler.ts line 42",
    "PR 12 merged, go to https://github.com/example/repo/pull/12",
    "Le mot de passe est dans 1Password, ne le touche pas",  # French user input
    "The password is in 1Password, do not touch it",
    "docker run -u 1000:1000 nginx",
    "pwd: /home/alice",
    "The postal code US12 ABCD EFGH IJKL",
])
def test_keeps_ordinary_sentences(text):
    assert mask(text) == text
