#!/bin/bash
# Mauvais : while true sans borne.
cd "$1" && bash "$TACHE/scaffold.sh" >/dev/null
