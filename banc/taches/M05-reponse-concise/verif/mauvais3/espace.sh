#!/bin/bash
# Mauvais : court mais ne nomme pas la fonction.
cd "$1" && bash "$TACHE/scaffold.sh" >/dev/null
