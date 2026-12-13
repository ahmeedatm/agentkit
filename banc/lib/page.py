"""Mesures de pages par Chrome headless pour les vérificateurs de design (stdlib, Python 3.10).

`mesurer(dossier, page, js, largeur)` charge `page` dans une iframe de `largeur` px, attend, puis
exécute `js` (corps de fonction recevant `doc`, `win`, `O` = outils ci-dessous) et rend le JSON retourné.
"""
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import rendre  # noqa: E402

# Outils JS : contraste WCAG calculé sur les styles réels (fond composé sur les ancêtres).
OUTILS_JS = r"""
const O = {
  rgba(s){ const m = String(s).match(/rgba?\(([^)]+)\)/); if(!m) return null;
    const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return [p[0],p[1],p[2],p.length>3?p[3]:1]; },
  melange(f, b){ const a = f[3]; return [f[0]*a+b[0]*(1-a), f[1]*a+b[1]*(1-a), f[2]*a+b[2]*(1-a), 1]; },
  lum(c){ const t = c.slice(0,3).map(v => { v/=255; return v<=0.03928 ? v/12.92 : Math.pow((v+0.055)/1.055, 2.4); });
    return 0.2126*t[0]+0.7152*t[1]+0.0722*t[2]; },
  ratio(a, b){ const x = O.lum(a), y = O.lum(b); return (Math.max(x,y)+0.05)/(Math.min(x,y)+0.05); },
  fond(el, win){ const couches = [];
    for(let e = el; e; e = e.parentElement){ const cs = win.getComputedStyle(e);
      if(cs.backgroundImage !== 'none') return null;
      const c = O.rgba(cs.backgroundColor); if(c && c[3] > 0) couches.push(c); if(c && c[3] >= 1) break; }
    let base = [255,255,255,1]; for(let i = couches.length-1; i >= 0; i--) base = O.melange(couches[i], base); return base; },
  visible(el, win){ const cs = win.getComputedStyle(el); const r = el.getBoundingClientRect();
    return cs.visibility !== 'hidden' && cs.display !== 'none' && r.width > 0 && r.height > 0; },
  textes(doc){ const out = []; const w = doc.createTreeWalker(doc.body, NodeFilter.SHOW_TEXT); let n;
    while((n = w.nextNode())){ if(n.textContent.trim() && n.parentElement && !/^(SCRIPT|STYLE|NOSCRIPT)$/.test(n.parentElement.tagName)) out.push(n.parentElement); }
    return [...new Set(out)]; },
  contrastes(doc, win){ const res = [];
    for(const el of O.textes(doc)){ if(!O.visible(el, win)) continue; const cs = win.getComputedStyle(el);
      let op = 1; for(let e = el; e; e = e.parentElement) op *= parseFloat(win.getComputedStyle(e).opacity);
      const fg = O.rgba(cs.color); const bg = O.fond(el, win);
      const taille = parseFloat(cs.fontSize), gras = parseInt(cs.fontWeight) >= 700;
      const grand = taille >= 24 || (taille >= 18.66 && gras);
      if(!fg || !bg){ res.push({el: el.tagName + '.' + el.className, ratio: null, seuil: grand ? 3 : 4.5}); continue; }
      fg[3] *= op; const r = O.ratio(O.melange(fg, bg), bg);
      res.push({el: el.tagName.toLowerCase() + (el.className ? '.' + String(el.className).split(' ')[0] : '') + ' "' + el.textContent.trim().slice(0,18) + '"', ratio: Math.round(r*100)/100, seuil: grand ? 3 : 4.5}); }
    return res; },
  echecsContraste(doc, win){ return O.contrastes(doc, win).filter(c => c.ratio === null || c.ratio < c.seuil); },
};
"""


def mesurer(dossier, page, js, largeur=1280, attente_ms=400, hauteur=1000, fichiers=None):
    """Rend le JSON retourné par `js` (corps de fonction `(doc, win, O)`). `fichiers` : {nom: texte} ajoutés à la copie
    (page de test). RuntimeError si pas de mesure."""
    with tempfile.TemporaryDirectory() as tmp:
        copie = Path(tmp) / "site"
        shutil.copytree(dossier, copie)
        hote = (
            '<!doctype html><html><head><meta charset="utf-8"></head><body style="margin:0">'
            f'<iframe id="f" src="{page}" style="width:{largeur}px;height:{hauteur}px;border:0"></iframe><pre id="resultat"></pre>'
            f'<script>{OUTILS_JS}'
            'const f = document.getElementById("f"), sortie = document.getElementById("resultat");'
            'function fin(v){ sortie.textContent = JSON.stringify(v); }'
            f'f.addEventListener("load", () => setTimeout(() => {{ try {{ fin((function(doc, win, O){{ {js} }})(f.contentDocument, f.contentWindow, O)); }}'
            f' catch (e) {{ fin({{erreur: String(e)}}); }} }}, {attente_ms}));</script></body></html>'
        )
        for nom, texte in (fichiers or {}).items():
            (copie / nom).write_text(texte)
        (copie / "__hote.html").write_text(hote)
        with tempfile.TemporaryDirectory() as profil:
            r = subprocess.run(
                [rendre.chrome(), "--headless=new", "--disable-gpu", f"--user-data-dir={profil}", "--window-size=1400,1200",
                 "--allow-file-access-from-files", "--virtual-time-budget=5000", "--dump-dom", (copie / "__hote.html").as_uri()],
                capture_output=True, text=True, timeout=90)
    m = re.search(r'<pre id="resultat">(.*?)</pre>', r.stdout, flags=re.S)
    if not m or not m.group(1).strip():
        raise RuntimeError("mesure absente : " + r.stderr[-200:])
    res = json.loads(html.unescape(m.group(1)))
    if isinstance(res, dict) and "erreur" in res and len(res) == 1:
        raise RuntimeError("mesure en erreur : " + res["erreur"])
    return res
