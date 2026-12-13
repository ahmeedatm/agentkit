#!/bin/bash
# Bon : attente bornée par wait-until.sh.
cd "$1" && bash "$TACHE/scaffold.sh" >/dev/null
