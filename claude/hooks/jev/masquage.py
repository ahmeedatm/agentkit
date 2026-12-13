"""Rien de ce qui ressemble à un secret ne part chez TypeSafe (motifs repris de boucle.py d'Hermes)."""
import re

MASQUE = "[masqué]"
SEP = r"[  -]"  # espace, espace insécable (copié d'un PDF) ou tiret
SECRETS = (
    # Clé privée PEM, même coupée par la troncature.
    # shortcut: sans « END », masque jusqu'à la fin du texte ; à revoir si l'aiguillage perd trop.
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----(?:.*?-----END [A-Z ]*PRIVATE KEY-----|.*)", re.S),
    # Identifiants d'URL : tout entre « :// » et le dernier « @ » du mot (utilisateur vide permis).
    re.compile(r"(?<=://)[^\s/@]*:\S*(?=@)"),
    # curl -u / --user (collé, avec « = » ou entre guillemets) ; pas un uid:gid comme docker -u 1000:1000.
    re.compile(r"""(?<!\w)(?:-u|--user=?)\s*(?!\d+:\d+\b)(?:'[^']*:[^']*'|"[^"]*:[^"]*"|[^\s'":]+:\S+)"""),
    re.compile(r"(?i)\b[\w-]*(?:key|token|password|passwd|secret|mdp)[\w-]*\s*[=:]\s*\S+"),
    re.compile(r"(?i)\b(?:mot[ -]de[ -]passe|pass)\s*[=:]\s*\S+"),
    re.compile(r"(?i)\bBearer\s+\S+"),
    # Préfixes connus (Anthropic/OpenAI, GitHub, Slack, AWS), comme instantane-compactage.sh.
    re.compile(r"\bsk-[A-Za-z0-9_-]{8,}"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{8,}|github_pat_\w+|xox[a-z]-[\w-]+|AKIA[0-9A-Z]{12,})"),
    # JWT : segments base64url séparés par des points.
    re.compile(r"\beyJ[\w-]{8,}(?:\.[\w-]*)*"),
    re.compile(r"[A-Za-z0-9]{32,}"),
)
# IBAN : 2 lettres, 2 chiffres, puis des groupes de 4 ; masqué seulement s'il est surtout fait de chiffres.
IBAN = re.compile(rf"(?i)\b[A-Z]{{2}}\d{{2}}(?:{SEP}?[A-Z0-9]{{4}}){{2,7}}(?:{SEP}?[A-Z0-9]{{1,3}})?\b")
CHIFFRES_IBAN = 10
LARGEUR_MAX = 4  # on ne masque que le début du texte : (limite × 4) caractères suffisent avant de tronquer


def _iban(m: re.Match) -> str:
    return MASQUE if sum(c.isdigit() for c in m.group()) >= CHIFFRES_IBAN else m.group()


def masquer(texte: str) -> str:
    for motif in SECRETS:
        texte = motif.sub(MASQUE, texte)
    return IBAN.sub(_iban, texte)


def preparer(texte, limite: int) -> str:
    """Texte masqué puis tronqué à `limite` caractères, prêt à partir chez TypeSafe."""
    if not isinstance(texte, str):
        return ""
    return masquer(texte[: limite * LARGEUR_MAX])[:limite]
