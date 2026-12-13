"""Lecture d'une trace stream-json de `claude -p` : agrégats d'un run et événement init."""
import json
from pathlib import Path


def evenements(chemin):
    out = []
    for ligne in Path(chemin).read_text(errors="replace").splitlines():
        try:
            e = json.loads(ligne)
        except ValueError:
            continue
        if isinstance(e, dict):
            out.append(e)
    return out


def resume(chemin):
    """Agrégats d'un run. `tokens_in` = entrée + cache créé + cache lu. `complet` : l'événement result existe."""
    evts = evenements(chemin)
    init = next((e for e in evts if e.get("type") == "system" and e.get("subtype") == "init"), {})
    res = next((e for e in reversed(evts) if e.get("type") == "result"), None)
    usage = (res or {}).get("usage") or {}
    entree = sum(usage.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return {
        "complet": res is not None,
        "subtype": (res or {}).get("subtype"),
        "erreur": bool(res and res.get("is_error")),
        "tours": (res or {}).get("num_turns"),
        "cout_usd": (res or {}).get("total_cost_usd"),
        "duree_s": round(((res or {}).get("duration_ms") or 0) / 1000, 1) if res else None,
        "tokens_in": entree if res else None,
        "tokens_out": usage.get("output_tokens") if res else None,
        "modele": init.get("model"),
        "claude_code": init.get("claude_code_version"),
        "skills": list(init.get("skills") or []),
        "plugins": [p.get("name") if isinstance(p, dict) else p for p in init.get("plugins") or []],
    }


def isolation(nu, stack):
    """Test d'isolation sur deux résumés : le bras nu n'a que la base intégrée (aucun `asif:*`, aucun plugin asif),
    le bras stack ajoute des skills `asif:*` et rien d'autre que `asif:*`."""
    base = set(nu["skills"])
    ajouts = sorted(set(stack["skills"]) - base)
    problemes = []
    if any(s.startswith("asif:") for s in nu["skills"]) or "asif" in nu["plugins"]:
        problemes.append("le bras nu charge asif")
    if not any(s.startswith("asif:") for s in ajouts):
        problemes.append("le bras stack n'a aucun skill asif:*")
    hors = [s for s in ajouts if not s.startswith("asif:")]
    if hors:
        problemes.append("skills hors base et hors asif dans stack : " + ", ".join(hors))
    return {"ok": not problemes, "problemes": problemes, "base": len(base), "ajouts": len(ajouts)}
