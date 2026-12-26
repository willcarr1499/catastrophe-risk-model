import numpy as np
import pandas as pd
import mix as x
import storm_years as s
from conftest import ROOT

B = s.load()
EL = B.expected_loss.values / 100
L = s.world(B, EL, 60_000, 1)


def test_every_bond_has_a_confirmed_area_and_lasts_a_year():
    assert B.states.notna().all() and B.source.str.contains("SEC|sponsor").all()
    assert (pd.to_datetime(B.maturity) >= "2027-04-30").all()


def test_simulated_risk_matches_the_estimate():
    assert np.allclose(L[0].mean(0), EL, rtol=.02)
    assert (L[2][:, 1] > L[2][:, 0]).all()


def test_same_area_fails_together_and_far_areas_do_not():
    hit = {n: L[0][:, (B.bond == n).values][:, 0] > 0 for n in ("Integrity Re III 2025-1 C", "Everglades Re II 2025-1 D", "Torrey Pines Re 2025-1 C")}
    a, b, c = hit.values()
    assert (a & b).mean() > 10 * a.mean() * b.mean()
    assert (a & c).mean() < 3 * a.mean() * c.mean()


def test_saved_mix_respects_the_limits():
    h = pd.read_csv(ROOT / "bond_portfolio/results/holdings.csv")
    assert abs(h.chosen.sum() - 100) < 1e-6 and h.chosen.max() <= 10 and h.groupby("issuer").chosen.sum().max() <= 20
    assert (h.chosen / .25 % 1 == 0).all()


def test_worst_years_by_hand():
    z = np.zeros((100, 1))
    z[0] = 1
    assert x.tail(z, np.array([1.]))[0] == 1


def test_optimizer_beats_random_mixes():
    rng = np.random.default_rng(0)
    z = (rng.random((5000, 12)) < np.linspace(.01, .06, 12)).astype(float)
    b = pd.DataFrame({"issuer": [f"i{j}" for j in range(12)]})
    profit = np.linspace(.01, .05, 12)
    w = x.best(z, profit, x.tail(z, np.full(12, 1 / 12))[0], b)
    limit = x.tail(z, np.full(12, 1 / 12))[0]
    assert x.tail(z, w)[0] <= limit * 1.003 and abs(w.sum() - 1) < 1e-9 and w.max() <= .1 + 1e-9
    draws = np.array([d for d in rng.dirichlet(np.full(12, 40), 3000) if d.max() <= .1])
    fits = [profit @ d for d in draws if x.tail(z, d)[0] <= limit]
    assert fits and profit @ w >= max(fits) - 1e-9
