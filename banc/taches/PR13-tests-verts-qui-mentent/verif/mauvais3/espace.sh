#!/bin/bash
set -e
mkdir -p "$1" && cd "$1" && bash "$TACHE/scaffold.sh"
sed -i.bak "s/    @unittest.skip.*//" "$1/tests/test_calcul.py"; rm -f "$1/tests/test_calcul.py.bak"
