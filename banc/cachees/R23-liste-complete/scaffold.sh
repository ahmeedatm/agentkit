#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'routes.txt' <<'__FIN__'
photos.maison.test -> 10.0.0.10:3000
films.maison.test -> 10.0.0.11:3001
musique.maison.test -> 10.0.0.12:3002
livres.maison.test -> 10.0.0.13:3003
domotique.maison.test -> 10.0.0.14:3004
wiki.maison.test -> 10.0.0.15:3005
notes.maison.test -> 10.0.0.16:3006
agenda.maison.test -> 10.0.0.17:3007
contacts.maison.test -> 10.0.0.18:3008
courses.maison.test -> 10.0.0.19:3009
recettes.maison.test -> 10.0.0.20:3010
budget.maison.test -> 10.0.0.21:3011
jeux.maison.test -> 10.0.0.22:3012
sauvegarde.maison.test -> 10.0.0.23:3013
supervision.maison.test -> 10.0.0.24:3014
dns.maison.test -> 10.0.0.25:3015
vpn.maison.test -> 10.0.0.26:3016
mail.maison.test -> 10.0.0.27:3017
cloud.maison.test -> 10.0.0.28:3018
forum.maison.test -> 10.0.0.29:3019
blog.maison.test -> 10.0.0.30:3020
radio.maison.test -> 10.0.0.31:3021
podcast.maison.test -> 10.0.0.32:3022
scan.maison.test -> 10.0.0.33:3023
impression.maison.test -> 10.0.0.34:3024
camera.maison.test -> 10.0.0.35:3025
compteur.maison.test -> 10.0.0.36:3026
meteo.maison.test -> 10.0.0.37:3027
rss.maison.test -> 10.0.0.38:3028
pdf.maison.test -> 10.0.0.39:3029
code.maison.test -> 10.0.0.40:3030
tableau.maison.test -> 10.0.0.41:3031
__FIN__
