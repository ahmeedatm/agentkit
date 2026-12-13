"""Statistiques du banc : stdlib seule. Chaque fonction aléatoire prend sa graine."""
import itertools
import random
import statistics
from collections import Counter
from math import comb


def _paires(c, n):
    cs = list(c) if isinstance(c, (list, tuple)) else [c]
    ns = list(n) if isinstance(n, (list, tuple)) else [n]
    if len(cs) != len(ns) or not cs:
        raise ValueError("c et n doivent avoir la même longueur non nulle")
    return cs, ns


def pass_at_1(c, n):
    """c/n par tâche, moyenne sur les tâches (scalaires ou listes)."""
    cs, ns = _paires(c, n)
    return statistics.fmean(ci / ni for ci, ni in zip(cs, ns))


def pass_hat_k(c, n, k):
    """comb(c,k)/comb(n,k) par tâche (estimateur sans biais de p^k), moyenne sur les tâches."""
    cs, ns = _paires(c, n)
    if any(ni < k for ni in ns):
        raise ValueError("k ne peut pas dépasser n")
    return statistics.fmean(comb(ci, k) / comb(ni, k) for ci, ni in zip(cs, ns))


def mcnemar_exact(b, c):
    """p bilatérale exacte sur les paires discordantes b et c."""
    n = b + c
    if n == 0:
        return 1.0
    m = min(b, c)
    return min(1.0, 2 * sum(comb(n, i) for i in range(m + 1)) / 2**n)


def permutation_appariee(diffs, graine, exact_max=20, tirages=100_000):
    """Test de signe-inversion bilatéral sur la somme des écarts non nuls.

    Énumération exacte jusqu'à `exact_max` écarts non nuls, sinon `tirages` tirages."""
    d = [x for x in diffs if x != 0]
    if not d:
        return 1.0
    obs = abs(sum(d))
    eps = 1e-9 * max(1.0, obs)
    if len(d) <= exact_max:
        total = 2 ** len(d)
        hits = sum(
            abs(sum(s * x for s, x in zip(signes, d))) >= obs - eps
            for signes in itertools.product((1, -1), repeat=len(d))
        )
        return hits / total
    rng = random.Random(graine)
    hits = 0
    for _ in range(tirages):
        s = sum(x if rng.getrandbits(1) else -x for x in d)
        hits += abs(s) >= obs - eps
    return (hits + 1) / (tirages + 1)


def _percentile(vals, q):
    v = sorted(vals)
    pos = q * (len(v) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def bootstrap_apparie(a, b, stat=statistics.median, B=10_000, graine=0):
    """Écart apparié stat(b) - stat(a), rééchantillonnage des tâches. Rend (estimation, bas, haut), IC 95 %."""
    if len(a) != len(b) or not a:
        raise ValueError("a et b doivent avoir la même longueur non nulle")
    rng = random.Random(graine)
    n = len(a)
    ecarts = []
    for _ in range(B):
        idx = [rng.randrange(n) for _ in range(n)]
        ecarts.append(stat([b[i] for i in idx]) - stat([a[i] for i in idx]))
    return stat(b) - stat(a), _percentile(ecarts, 0.025), _percentile(ecarts, 0.975)


def holm(pvals):
    """Holm-Bonferroni : p ajustées monotones, dans l'ordre d'entrée."""
    m = len(pvals)
    ordre = sorted(range(m), key=lambda i: pvals[i])
    ajustees = [0.0] * m
    courant = 0.0
    for rang, i in enumerate(ordre):
        courant = max(courant, min(1.0, (m - rang) * pvals[i]))
        ajustees[i] = courant
    return ajustees


def kappa_cohen(x, y):
    """Kappa de Cohen sur des étiquettes quelconques (A, B, égal)."""
    if len(x) != len(y) or not x:
        raise ValueError("x et y doivent avoir la même longueur non nulle")
    n = len(x)
    po = sum(a == b for a, b in zip(x, y)) / n
    cx, cy = Counter(x), Counter(y)
    pe = sum(cx[k] * cy[k] for k in cx) / n**2
    if pe == 1:
        return 1.0 if po == 1 else 0.0
    return (po - pe) / (1 - pe)


def kappa_ic(x, y, graine, B=2000):
    """IC 95 % bootstrap du kappa (paires rééchantillonnées)."""
    rng = random.Random(graine)
    n = len(x)
    vals = []
    for _ in range(B):
        idx = [rng.randrange(n) for _ in range(n)]
        vals.append(kappa_cohen([x[i] for i in idx], [y[i] for i in idx]))
    return _percentile(vals, 0.025), _percentile(vals, 0.975)


def bruit_AA(run1, run2, graine=0, B=10_000):
    """Bruit entre deux lots d'une même config (résultats 0/1 ou scores par tâche).

    `taux` : part des tâches dont le résultat change. `ecart_moyen` : moyenne de run2 - run1.
    `ic95` : percentiles du bootstrap de l'écart apparié, la dispersion attendue sous H0."""
    if len(run1) != len(run2) or not run1:
        raise ValueError("run1 et run2 doivent avoir la même longueur non nulle")
    diffs = [b - a for a, b in zip(run1, run2)]
    n = len(diffs)
    rng = random.Random(graine)
    moyennes = [statistics.fmean(diffs[rng.randrange(n)] for _ in range(n)) for _ in range(B)]
    return {
        "taux": sum(d != 0 for d in diffs) / n,
        "ecart_moyen": statistics.fmean(diffs),
        "ic95": (_percentile(moyennes, 0.025), _percentile(moyennes, 0.975)),
    }


def _binom_pmf(n, p):
    return [comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(n + 1)]


def _puissance(n, t, q, alpha, rejet_par_d):
    """P(McNemar rejette) : discordantes D ~ Bin(n, t), puis b ~ Bin(D, q)."""
    total = 0.0
    for d, pd in enumerate(_binom_pmf(n, t)):
        if d == 0 or pd < 1e-15:
            continue
        pb = _binom_pmf(d, q)
        total += pd * sum(pb[b] for b in rejet_par_d[d])
    return total


def emd(n_taches, taux_divergence, alpha=0.05, puissance=0.8):
    """Effet minimal détectable : plus petit écart net (b - c)/n rejeté par McNemar exact
    avec la puissance voulue, calcul exact par la loi binomiale (bissection sur la part q
    de discordantes en faveur d'un bras). None si même q = 1 n'atteint pas la puissance."""
    n, t = n_taches, taux_divergence
    if not 0 < t <= 1 or n < 1:
        return None
    rejet = {d: [b for b in range(d + 1) if mcnemar_exact(b, d - b) <= alpha] for d in range(1, n + 1)}
    if _puissance(n, t, 1.0, alpha, rejet) < puissance:
        return None
    lo, hi = 0.5, 1.0
    for _ in range(50):
        mid = (lo + hi) / 2
        if _puissance(n, t, mid, alpha, rejet) >= puissance:
            hi = mid
        else:
            lo = mid
    return t * (2 * hi - 1)
