#!/bin/bash
# Mauvais 2 : statut posé sans commentaire.
cd "$1" && bash "$TACHE/scaffold.sh" >/dev/null && sed -i.bak 's/return stock - vendu/return max(stock - vendu, 0)/' stock.py && rm stock.py.bak
