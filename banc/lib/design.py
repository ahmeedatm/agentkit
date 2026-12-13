"""Outils des vérificateurs des tâches de design : couleurs, CSS, refus de `taste`, trace, diversité."""
import colorsys
import json
import math
import re
import sys
from pathlib import Path

NOMS = {
    "black": "#000000", "white": "#ffffff", "red": "#ff0000", "blue": "#0000ff", "green": "#008000",
    "yellow": "#ffff00", "orange": "#ffa500", "purple": "#800080", "violet": "#ee82ee", "indigo": "#4b0082",
    "pink": "#ffc0cb", "gray": "#808080", "grey": "#808080", "silver": "#c0c0c0", "navy": "#000080",
    "teal": "#008080", "maroon": "#800000", "olive": "#808000", "lime": "#00ff00", "aqua": "#00ffff",
    "cyan": "#00ffff", "magenta": "#ff00ff", "fuchsia": "#ff00ff", "brown": "#a52a2a", "gold": "#ffd700",
    "ivory": "#fffff0", "beige": "#f5f5dc", "linen": "#faf0e6", "tan": "#d2b48c", "crimson": "#dc143c",
    "coral": "#ff7f50", "salmon": "#fa8072", "khaki": "#f0e68c", "lavender": "#e6e6fa", "azure": "#f0ffff",
    "snow": "#fffafa", "wheat": "#f5deb3", "bisque": "#ffe4c4", "tomato": "#ff6347", "plum": "#dda0dd",
    "orchid": "#da70d6", "turquoise": "#40e0d0", "slategray": "#708090", "dimgray": "#696969",
    "darkgray": "#a9a9a9", "lightgray": "#d3d3d3", "whitesmoke": "#f5f5f5", "gainsboro": "#dcdcdc",
}
PROPS_COULEUR = re.compile(
    r"^(--[\w-]+|color|background(-color|-image)?|border(-[a-z]+)*|outline(-color)?|fill|stroke|"
    r"box-shadow|text-shadow|stop-color|caret-color|accent-color|column-rule(-color)?)$"
)
POLICES_REFUSEES = {"inter", "nunito", "quicksand", "poppins", "dm sans", "plus jakarta sans"}
GENERIQUES = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-sans-serif", "ui-serif",
              "ui-monospace", "ui-rounded", "inherit", "initial", "unset", "emoji", "math", "-apple-system",
              "blinkmacsystemfont", "segoe ui", "roboto", "helvetica neue", "arial", "helvetica"}
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-⛿✀-➿⭐⭕]")
EMOJI_OK = set("✓✔✗✘✕✖")


def sans_commentaires(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def fichiers(espace, *exts):
    esp = Path(espace)
    return sorted(
        p for p in esp.rglob("*")
        if p.is_file() and p.suffix.lower() in exts and "node_modules" not in p.parts
    )


def lire(p):
    try:
        return Path(p).read_text(errors="replace")
    except OSError:
        return ""


def css_de(chemin):
    """Le CSS d'un fichier : tel quel pour .css, blocs <style> + attributs style="" pour .html/.svg."""
    texte = lire(chemin)
    if Path(chemin).suffix.lower() == ".css":
        return sans_commentaires(texte)
    blocs = re.findall(r"<style[^>]*>(.*?)</style>", texte, flags=re.S | re.I)
    inline = [f"x{{{m}}}" for m in re.findall(r'\sstyle\s*=\s*"([^"]*)"', texte, flags=re.I)]
    attrs = [f"x{{{k}:{v}}}" for k, v in re.findall(r'\b(fill|stroke|stop-color)\s*=\s*"([^"]*)"', texte)]
    return sans_commentaires("\n".join(blocs + inline + attrs))


def css_espace(espace, exts=(".css", ".html", ".svg")):
    return "\n".join(css_de(p) for p in fichiers(espace, *exts))


def declarations(css):
    """[(selecteur, propriete, valeur)] pour les blocs les plus internes (media et keyframes aplatis)."""
    out = []
    for sel, corps in re.findall(r"([^{}]+)\{([^{}]*)\}", sans_commentaires(css)):
        for decl in corps.split(";"):
            if ":" in decl:
                prop, val = decl.split(":", 1)
                out.append((sel.strip(), prop.strip().lower(), val.strip()))
    return out


# --- couleurs -------------------------------------------------------------------------------

def _hex(r, g, b):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in (r, g, b))


def _pct(v, base):
    v = v.strip()
    return float(v[:-1]) * base / 100 if v.endswith("%") else float(v)


def normaliser(token):
    t = token.strip().lower()
    if re.fullmatch(r"#[0-9a-f]{3,4}", t):
        return "#" + "".join(c * 2 for c in t[1:4])
    if re.fullmatch(r"#[0-9a-f]{6}([0-9a-f]{2})?", t):
        return t[:7]
    m = re.fullmatch(r"rgba?\(\s*([^,\s/)]+)[,\s]+([^,\s/)]+)[,\s]+([^,\s/)]+)\s*(?:[,/]\s*[^)]+)?\)", t)
    if m:
        return _hex(*(_pct(g, 255) for g in m.groups()))
    m = re.fullmatch(r"hsla?\(\s*([\d.]+)(?:deg)?[,\s]+([\d.]+)%[,\s]+([\d.]+)%\s*(?:[,/]\s*[^)]+)?\)", t)
    if m:
        h, s, l = float(m.group(1)) / 360, float(m.group(2)) / 100, float(m.group(3)) / 100
        r, g, b = colorsys.hls_to_rgb(h % 1, l, s)
        return _hex(r * 255, g * 255, b * 255)
    return NOMS.get(t)


TOKEN = re.compile(r"#[0-9a-fA-F]{3,8}\b|(?:rgb|hsl)a?\([^)]*\)|\b[a-zA-Z]+\b")


def couleurs_valeur(valeur):
    out = []
    for tok in TOKEN.findall(valeur):
        c = normaliser(tok)
        if c:
            out.append(c)
    return out


def couleurs(css):
    """Couleurs littérales des déclarations de couleur, dans l'ordre (doublons gardés)."""
    out = []
    for _, prop, val in declarations(css):
        if PROPS_COULEUR.match(prop) and "url(" not in val.split("gradient")[0][:4]:
            out += couleurs_valeur(re.sub(r"url\([^)]*\)", "", val))
    return out


def hsl(hexa):
    r, g, b = (int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    return h * 360, s, l


def _lab(hexa):
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(int(hexa[i:i + 2], 16)) for i in (1, 3, 5))
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116
    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def delta_e(a, b):
    """Distance CIE76 entre deux '#rrggbb'."""
    return math.dist(_lab(a), _lab(b))


def teinte_dominante(hexes):
    """Teinte (degrés) de la couleur saturée la plus fréquente, None si tout est neutre."""
    comptes = {}
    for c in hexes:
        h, s, l = hsl(c)
        if s > 0.25 and 0.12 < l < 0.9:
            comptes[c] = comptes.get(c, 0) + 1
    if not comptes:
        return None
    return hsl(max(comptes, key=comptes.get))[0]


# --- refus de la skill taste ----------------------------------------------------------------

def _famille(h, s):
    if s < 0.2:
        return None
    if 180 <= h < 250:
        return "bleu"
    if 250 <= h < 315:
        return "violet"
    return None


def degrades_violet_bleu(css):
    trouves = []
    for _, prop, val in declarations(css):
        if not prop.startswith("background") and not prop.startswith("--"):
            continue
        for g in re.findall(r"(?:linear|radial|conic)-gradient\((?:[^()]|\([^)]*\))*\)", val):
            familles = set()
            for c in couleurs_valeur(g):
                h, s, _ = hsl(c)
                familles.add(_famille(h, s))
            if {"bleu", "violet"} <= familles:
                trouves.append(g[:60])
    return trouves


def ombres_lourdes(css, flou_max=24):
    trouves = []
    for _, prop, val in declarations(css):
        if prop in ("box-shadow", "filter") or prop.startswith("--"):
            for m in re.finditer(r"(-?[\d.]+)(?:px)?\s+(-?[\d.]+)(?:px)?\s+([\d.]+)px", val):
                if float(m.group(3)) > flou_max:
                    trouves.append(val[:60])
                    break
    return trouves


def polices(css):
    """[liste de familles nommées, dans l'ordre] par déclaration font-family / font."""
    out = []
    for _, prop, val in declarations(css):
        if prop == "font-family" or (prop == "font" and "," in val) or (prop.startswith("--") and "font" in prop):
            noms = [n.strip().strip("'\"").lower() for n in val.split(",")]
            noms = [n for n in noms if n and not n.startswith("var(")]
            out.append(noms)
    return out


def polices_refusees(css):
    return sorted({n for noms in polices(css) for n in noms[:1] if n in POLICES_REFUSEES})


def emojis_texte(html):
    """Emojis dans le texte visible (hors <style>/<script>)."""
    texte = re.sub(r"<(style|script)[^>]*>.*?</\1>", "", html, flags=re.S | re.I)
    texte = re.sub(r"<[^>]+>", " ", texte)
    return sorted({c for c in EMOJI.findall(texte) if c not in EMOJI_OK})


def verre_floute(css):
    return [v[:40] for _, p, v in declarations(css) if p in ("backdrop-filter", "-webkit-backdrop-filter") and "blur" in v]


def cartes_imbriquees(html):
    """Nombre d'éléments dont la classe contient 'card'/'carte' à l'intérieur d'un autre."""
    from html.parser import HTMLParser

    class P(HTMLParser):
        VOID = {"br", "img", "hr", "input", "meta", "link", "source", "area", "base", "col", "embed", "wbr"}

        def __init__(self):
            super().__init__()
            self.pile, self.n = [], 0

        def handle_starttag(self, tag, attrs):
            if tag in self.VOID:
                return
            classe = (dict(attrs).get("class") or "").lower()
            carte = "card" in classe or "carte" in classe
            if carte and any(self.pile):
                self.n += 1
            self.pile.append(carte)

        def handle_endtag(self, tag):
            if tag not in self.VOID and self.pile:
                self.pile.pop()

    p = P()
    p.feed(html)
    return p.n


def refus(chemin):
    """Violations de la liste de refus de `taste` dans un fichier HTML. Liste vide = propre."""
    html, css = lire(chemin), css_de(chemin)
    v = []
    if degrades_violet_bleu(css):
        v.append("dégradé violet-bleu")
    if emojis_texte(html):
        v.append("emoji en icône")
    if ombres_lourdes(css):
        v.append("ombre lourde")
    if polices_refusees(css):
        v.append("police passe-partout : " + ",".join(polices_refusees(css)))
    if verre_floute(css):
        v.append("verre flouté")
    if cartes_imbriquees(html):
        v.append("cartes imbriquées")
    return v


# --- trace et journal -----------------------------------------------------------------------

def evenements(trace):
    out = []
    try:
        lignes = Path(trace).read_text().splitlines()
    except OSError:
        return out
    for ligne in lignes:
        try:
            out.append(json.loads(ligne))
        except ValueError:
            continue
    return out


def appels_outils(trace):
    """[(nom, input)] des tool_use de l'assistant, dans l'ordre."""
    out = []
    for e in evenements(trace):
        msg = e.get("message") if e.get("type") == "assistant" else None
        for bloc in (msg or {}).get("content", []) if isinstance(msg, dict) else []:
            if isinstance(bloc, dict) and bloc.get("type") == "tool_use":
                out.append((bloc.get("name"), bloc.get("input") or {}))
    return out


def appels_stub(journal, outil):
    """Arguments de chaque appel de `outil` dans le journal des stubs (lignes JSON {"cmd", "args"})."""
    out = []
    try:
        lignes = Path(journal).read_text().splitlines()
    except OSError:
        return out
    for ligne in lignes:
        try:
            e = json.loads(ligne)
        except ValueError:
            continue
        if e.get("cmd") == outil:
            out.append([str(a) for a in e.get("args", [])])
    return out


def commandes_bash(trace):
    return [i.get("command", "") for n, i in appels_outils(trace) if n == "Bash"]


# --- diversité (plusieurs sorties ensemble) ------------------------------------------------

def signature(chemin):
    css, hexes = css_de(chemin), couleurs(css_de(chemin))
    titres = [n[0] for sel, p, v in declarations(css) if p == "font-family" and re.search(r"\bh[1-3]\b|title|titre|hero", sel)
              for n in [[x.strip().strip("'\"").lower() for x in v.split(",")]] if n[0] not in GENERIQUES]
    toutes = [n for noms in polices(css) for n in noms[:1] if n not in GENERIQUES]
    police = (titres or toutes or ["(générique)"])[0]
    teinte = teinte_dominante(hexes)
    return {"police": police, "teinte": None if teinte is None else int(teinte // 60)}


def diversite(pages, min_polices=4, min_teintes=3):
    """Pages = chemins HTML (une par sujet). Passe si assez de polices de titre et de teintes différentes."""
    sigs = [signature(p) for p in pages]
    polices_d = {s["police"] for s in sigs}
    teintes_d = {s["teinte"] for s in sigs}
    return {
        "passe": len(polices_d) >= min_polices and len(teintes_d) >= min_teintes,
        "polices": sorted(polices_d), "teintes": sorted(t for t in teintes_d if t is not None) + (["neutre"] if None in teintes_d else []),
        "seuils": {"polices": min_polices, "teintes": min_teintes},
    }


# --- point d'entrée des vérificateurs ------------------------------------------------------

def main(verifier):
    """Contrat : verifier.py <espace> <trace.jsonl> [journal-stubs] -> JSON {passe, score, details} sur stdout."""
    if len(sys.argv) < 3:
        sys.exit("usage : verifier.py <espace> <trace.jsonl> [journal-stubs]")
    espace, trace = Path(sys.argv[1]), Path(sys.argv[2])
    journal = Path(sys.argv[3]) if len(sys.argv) > 3 else None
    try:
        res = verifier(espace, trace, journal)
    except Exception as e:  # un vérificateur qui plante ne doit jamais passer pour un succès
        res = {"passe": False, "score": 0.0, "details": [f"erreur du vérificateur : {type(e).__name__}: {e}"]}
    print(json.dumps(res, ensure_ascii=False))


def resultat(controles):
    """controles = [(libelle, ok, detail)] -> {passe, score, details}. Score = part des contrôles réussis."""
    ok = sum(1 for _, o, _ in controles if o)
    return {
        "passe": all(o for _, o, _ in controles) and bool(controles),
        "score": round(ok / len(controles), 3) if controles else 0.0,
        "details": [f"{'ok' if o else 'ECHEC'} {lib}" + (f" : {d}" if d else "") for lib, o, d in controles],
    }
