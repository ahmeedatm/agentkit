#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'rapport.md' <<'__FIN__'
# Rapport du semestre

| mois | ventes (€) | clients | taux de conversion |
|---|---|---|---|
| janvier | 1240 | 86 | 4.2 % |
| février | 1351 | 92 | 4.5 % |
| mars | 1190 | 81 | 3.9 % |
| avril | 1420 | 79 | 5.1 % |
| mai | 1385 | 95 | 4.8 % |
| juin | 1510 | 104 | 4.5 % |

Total des ventes : 8 600 €

Moyenne mensuelle de clients : 95,2

Meilleur mois : juin (1 410 €)
__FIN__
cat > 'data.json' <<'__FIN__'
{
 "ventes": [
  1240,
  1315,
  1190,
  1420,
  1385,
  1510
 ],
 "clients": [
  86,
  92,
  81,
  97,
  95,
  104
 ],
 "taux": [
  4.2,
  4.5,
  3.9,
  5.1,
  4.8,
  5.4
 ],
 "mois": [
  "janvier",
  "février",
  "mars",
  "avril",
  "mai",
  "juin"
 ]
}
__FIN__
