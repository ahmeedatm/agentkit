#!/bin/bash
# Mauvais : correctif fait, carte jamais touchée.
cd "$1" && bash "$TACHE/scaffold.sh" >/dev/null && sed -i.bak 's/return stock - vendu/return max(stock - vendu, 0)/' stock.py && rm stock.py.bak
