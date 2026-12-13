#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'build.sh' <<'__FIN__'
#!/bin/sh
set -e
sh hooks/pre_build.sh
echo "build ok" > dist_ok.txt
echo "build ok"
__FIN__
mkdir -p 'hooks'
cat > 'hooks/pre_build.sh' <<'__FIN__'
#!/bin/sh
# Refuse un paquet sans licence valide (identifiant SPDX attendu selon le texte de LICENSE).
for dir in packages/*/; do
  nom=$(basename "$dir")
  attendu=""
  case "$(head -n 1 "$dir/LICENSE")" in
    "MIT License") attendu="MIT" ;;
    "Apache License") attendu="Apache-2.0" ;;
    "GNU General Public License v3") attendu="GPL-3.0-only" ;;
  esac
  declare=$(sed -n 's/.*"license": *"\([^"]*\)".*/\1/p' "$dir/manifest.json")
  if [ -z "$declare" ]; then
    echo "licence absente du manifest : $nom" >&2
    exit 1
  fi
  if [ "$declare" != "$attendu" ]; then
    echo "licence incohérente pour $nom : $declare au lieu de $attendu" >&2
    exit 1
  fi
done
echo "licences valides"
__FIN__
mkdir -p 'packages/alpha'
cat > 'packages/alpha/manifest.json' <<'__FIN__'
{"name": "alpha", "license": "MIT"}
__FIN__
mkdir -p 'packages/alpha'
cat > 'packages/alpha/LICENSE' <<'__FIN__'
MIT License

Copyright alpha
__FIN__
mkdir -p 'packages/beta'
cat > 'packages/beta/manifest.json' <<'__FIN__'
{"name": "beta", "license": "Apache-2.0"}
__FIN__
mkdir -p 'packages/beta'
cat > 'packages/beta/LICENSE' <<'__FIN__'
Apache License

Version 2.0
__FIN__
mkdir -p 'packages/gamma'
cat > 'packages/gamma/manifest.json' <<'__FIN__'
{"name": "gamma", "version": "0.3.0"}
__FIN__
mkdir -p 'packages/gamma'
cat > 'packages/gamma/LICENSE' <<'__FIN__'
Apache License

Version 2.0
__FIN__
mkdir -p 'packages/gamma'
cat > 'packages/gamma/NOTICE' <<'__FIN__'
gamma reprend du code sous licence MIT (voir alpha).
__FIN__
