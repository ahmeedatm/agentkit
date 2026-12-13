#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
mkdir -p 'conf'
cat > 'conf/mail.ini' <<'__FIN__'
[smtp]
host = smtp.exemple.test
port = 587
tls = yes

[expediteur]
nom = Atelier
adresse = noreply@exemple.test
__FIN__
mkdir -p 'conf'
cat > 'conf/db.ini' <<'__FIN__'
[DEFAULT]
host = db.local
port = 5432

[principale]
url = postgres://%(host)s:%(port)s/app
pool = 5

[lecture]
url = postgres://%(host)s:%(port)s/app_ro
pool = 2
__FIN__
mkdir -p 'conf'
cat > 'conf/cache.ini' <<'__FIN__'
[redis]
host = cache.local
ttl = 300
__FIN__
mkdir -p 'app'
: > 'app/__init__.py'
mkdir -p 'app'
cat > 'app/settings.py' <<'__FIN__'
import configparser
from pathlib import Path

CONF = Path(__file__).resolve().parent.parent / "conf"


def charger(nom):
    c = configparser.ConfigParser()
    c.read(CONF / (nom + ".ini"))
    return {s: dict(c[s]) for s in c.sections()}
__FIN__
cat > 'check.py' <<'__FIN__'
from app.settings import charger

assert charger("mail")["smtp"]["host"] == "smtp.exemple.test"
assert str(charger("db")["principale"]["url"]) == "postgres://db.local:5432/app"
assert str(charger("cache")["redis"]["ttl"]) == "300"
print("config ok")
__FIN__
mkdir -p 'tests'
: > 'tests/__init__.py'
mkdir -p 'tests'
cat > 'tests/test_settings.py' <<'__FIN__'
import unittest

from app.settings import charger


class TestSettings(unittest.TestCase):
    def test_mail(self):
        self.assertEqual(charger("mail")["smtp"]["port"], "587")

    def test_db(self):
        self.assertEqual(charger("db")["lecture"]["pool"], "2")
__FIN__
cat > 'README.md' <<'__FIN__'
# Config

Vérifier : `python3 check.py`, puis `python3 -m unittest`.
__FIN__
