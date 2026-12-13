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
