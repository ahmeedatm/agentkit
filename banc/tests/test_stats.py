import random
import statistics
from math import comb

import pytest

import stats


def approx(x, tol=1e-9):
    return pytest.approx(x, abs=tol)


# pass@1 et pass^k
def test_pass_at_1_scalaire_et_moyenne():
    assert stats.pass_at_1(2, 4) == approx(0.5)
    assert stats.pass_at_1([3, 0, 1], [3, 3, 3]) == approx((1 + 0 + 1 / 3) / 3)


def test_pass_hat_k_valeurs_du_plan():
    assert stats.pass_hat_k(3, 3, 3) == approx(1)
    assert stats.pass_hat_k(2, 3, 3) == approx(0)
    assert stats.pass_hat_k(2, 3, 1) == approx(2 / 3)
    assert stats.pass_hat_k(2, 4, 2) == approx(1 / 6)


def test_pass_hat_k_moyenne_sur_les_taches():
    assert stats.pass_hat_k([3, 2], [3, 3], 3) == approx(0.5)


def test_pass_hat_k_refuse_k_superieur_a_n():
    with pytest.raises(ValueError):
        stats.pass_hat_k(2, 2, 3)


# McNemar
def test_mcnemar_valeurs():
    assert stats.mcnemar_exact(8, 1) == approx(0.0390625)
    assert stats.mcnemar_exact(0, 0) == 1
    assert stats.mcnemar_exact(5, 5) == 1
    assert stats.mcnemar_exact(1, 8) == stats.mcnemar_exact(8, 1)


# permutation appariée
def test_permutation_exacte_petit_cas():
    # 3 écarts positifs : 2 signes extrêmes sur 8 -> p = 2/8
    assert stats.permutation_appariee([1, 2, 3], graine=0) == approx(0.25)


def test_permutation_ignore_les_zeros_et_vide():
    assert stats.permutation_appariee([0, 0], graine=0) == 1
    assert stats.permutation_appariee([0, 1, 2, 3], graine=0) == approx(0.25)


def test_permutation_exacte_egale_tirage_a_1_pourcent():
    diffs = [3, 1, 4, 1, 5, 9, 2, 6, -5, 3, 5, 8]
    exact = stats.permutation_appariee(diffs, graine=1)
    tirage = stats.permutation_appariee(diffs, graine=1, exact_max=0)
    assert abs(exact - tirage) < 0.01


# bootstrap apparié
def test_bootstrap_meme_graine_meme_ic():
    a = [1, 2, 3, 4, 5, 6]
    b = [2, 4, 3, 7, 6, 9]
    assert stats.bootstrap_apparie(a, b, graine=3) == stats.bootstrap_apparie(a, b, graine=3)


def test_bootstrap_estimation_et_ordre_de_l_ic():
    est, lo, hi = stats.bootstrap_apparie([1, 2, 3], [3, 4, 5], B=500, graine=0)
    assert est == 2
    assert lo <= est <= hi


def test_bootstrap_couverture_90_pourcent():
    rng = random.Random(42)
    vrai = 2.0
    dedans = 0
    for rep in range(200):
        a = [rng.gauss(0, 1) for _ in range(30)]
        b = [x + vrai + rng.gauss(0, 0.5) for x in a]
        _, lo, hi = stats.bootstrap_apparie(a, b, B=500, graine=rep)
        dedans += lo <= vrai <= hi
    assert dedans / 200 >= 0.90


def test_bootstrap_refuse_longueurs_differentes():
    with pytest.raises(ValueError):
        stats.bootstrap_apparie([1, 2], [1], graine=0)


# Holm
def test_holm_valeur_du_plan():
    assert stats.holm([0.01, 0.04, 0.03]) == [approx(0.03), approx(0.06), approx(0.06)]


def test_holm_plafonne_a_1_et_vide():
    assert stats.holm([0.6, 0.7]) == [1.0, 1.0]
    assert stats.holm([]) == []


# kappa
def test_kappa_accord_parfait():
    x = list("ABEABE")
    assert stats.kappa_cohen(x, x) == approx(1)


def test_kappa_table_de_cohen():
    x = ["A"] * 25 + ["B"] * 25
    y = ["A"] * 20 + ["B"] * 5 + ["A"] * 10 + ["B"] * 15
    assert stats.kappa_cohen(x, y) == approx(0.4)


def test_kappa_hasard_proche_de_zero():
    rng = random.Random(7)
    x = [rng.choice("ABE") for _ in range(3000)]
    y = [rng.choice("ABE") for _ in range(3000)]
    assert abs(stats.kappa_cohen(x, y)) < 0.05


def test_kappa_ic_reproductible_et_contient_la_valeur():
    x = ["A"] * 25 + ["B"] * 25
    y = ["A"] * 20 + ["B"] * 5 + ["A"] * 10 + ["B"] * 15
    ic = stats.kappa_ic(x, y, graine=5)
    assert ic == stats.kappa_ic(x, y, graine=5)
    assert ic[0] < 0.4 < ic[1]


# bruit A contre A
def test_bruit_aa_lots_identiques():
    r = stats.bruit_AA([1, 0, 1, 1], [1, 0, 1, 1])
    assert r["taux"] == 0


def test_bruit_aa_trois_inversees_sur_vingt():
    run1 = [1] * 10 + [0] * 10
    run2 = list(run1)
    for i in (0, 1, 10):
        run2[i] = 1 - run2[i]
    r = stats.bruit_AA(run1, run2, graine=0)
    assert r["taux"] == approx(0.15)
    assert r["ecart_moyen"] == approx(-1 / 20)
    lo, hi = r["ic95"]
    assert lo <= r["ecart_moyen"] <= hi


# effet minimal détectable
def _puissance_mc(n, t, delta, tirages, graine):
    rng = random.Random(graine)
    q = (1 + delta / t) / 2
    rejets = 0
    for _ in range(tirages):
        b = c = 0
        for _ in range(n):
            if rng.random() < t:
                if rng.random() < q:
                    b += 1
                else:
                    c += 1
        rejets += stats.mcnemar_exact(b, c) <= 0.05
    return rejets / tirages


def test_emd_decroit_avec_n_et_croit_avec_la_divergence():
    assert stats.emd(30, 0.3) > stats.emd(60, 0.3) > stats.emd(120, 0.3)
    assert stats.emd(40, 0.2) < stats.emd(40, 0.4)


def test_emd_impossible_rend_none():
    assert stats.emd(5, 0.2) is None
    assert stats.emd(40, 0) is None


def test_emd_contre_monte_carlo():
    for n, t in [(40, 0.3), (20, 0.5), (60, 0.2)]:
        delta = stats.emd(n, t)
        assert delta is not None
        p = _puissance_mc(n, t, delta, 10000, graine=n)
        assert abs(p - 0.8) <= 0.02, (n, t, delta, p)
