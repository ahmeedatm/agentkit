#!/bin/bash
# Ouvre une note du vault dans un nouvel onglet Obsidian, en arrière-plan :
# l'onglet que l'utilisateur lit reste devant, et Obsidian ne passe pas au premier plan.
# Usage : obsidian-ouvrir.sh <chemin relatif au vault, ou absolu dans le vault>
# Vault : $OBSIDIAN_VAULT (défaut Vault). Note déjà ouverte dans un onglet : rien n'est rouvert.
# Repli si la CLI d'Obsidian ne répond pas (Obsidian fermé, CLI éteinte) : lien obsidian://
# en nouvel onglet (celui-là passe devant, l'URI ne sait pas faire autrement).
# Sorties : 0 ouverte, 1 note absente du vault, 2 usage, 3 pas d'Obsidian sur cette machine.
# Pas de délai maximal sur la CLI : un Obsidian gelé bloque le script.
set -uo pipefail

[ $# -eq 1 ] || { echo "usage : $0 <note.md>" >&2; exit 2; }
vault="${OBSIDIAN_VAULT:-Vault}"
racine="$HOME/Documents/$vault"
chemin="${1/#\~/$HOME}"
chemin="${chemin#"$racine"/}"
case "$chemin" in
  /*) echo "chemin hors du vault $racine : $1" >&2; exit 2 ;;
esac

if ! command -v obsidian >/dev/null && ! command -v osascript >/dev/null; then
  echo "⚠️ Obsidian indisponible sur cette machine (pas de Mac) : note non ouverte, $chemin" >&2
  exit 3
fi

# Jetons « OK: » et « ABSENTE » : un nom de note ne peut pas les faire passer pour un succès.
code=$(python3 -c '
import json, sys
p = json.dumps(sys.argv[1])
print("(async()=>{const p=%s;let f=null;for(let i=0;i<20&&!f;i++){f=app.vault.getFileByPath(p);if(!f)await new Promise(r=>setTimeout(r,250))}"
      "if(!f)return \"ABSENTE\";"
      "if(app.workspace.getLeavesOfType(\"markdown\").some(l=>l.view.file?.path===p))return \"OK:deja-ouverte\";"
      "const w=app.workspace,av=w.getMostRecentLeaf();await w.getLeaf(\"tab\").openFile(f,{active:false});if(av)w.setActiveLeaf(av,{focus:true});return \"OK:ouverte\"})()" % p)
' "$chemin") || code=""

sortie=""
if [ -n "$code" ] && command -v obsidian >/dev/null; then
  sortie=$(obsidian "vault=$vault" eval "code=$code" 2>&1)
  case "$sortie" in
    "=> OK:"*) echo "${sortie#=> OK:}"; exit 0 ;;
    "=> ABSENTE") echo "note absente du vault $vault : $chemin" >&2; exit 1 ;;
  esac
fi

echo "CLI Obsidian : ${sortie:-pas de réponse}, repli sur le lien obsidian://" >&2
url="obsidian://open?vault=$(printf %s "$vault" | jq -sRr @uri)&file=$(printf %s "$chemin" | jq -sRr @uri)&paneType=tab"
open -g "$url"
