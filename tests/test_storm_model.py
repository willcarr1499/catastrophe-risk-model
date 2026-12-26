import numpy as np
import pandas as pd
import pytest
import model as m
import simulate as v

S = {"retention": 1000, "tower": 10500, "placed": 1.0, "uses": 2, "aggregate": []}


def events(*rows):
    return pd.DataFrame(rows, columns=["year", "loss"])


def test_reinsurance_pays_above_the_first_billion():
    ev = events((0, 600.), (1, 3000.), (2, 13000.))
    assert m.net_of_reinsurance(ev, np.zeros(3), S, 3).tolist() == [600, 1000, 2500]


def test_limit_can_be_used_twice_a_year_only():
    ev = events(*[(0, 11500.)] * 3)
    assert m.net_of_reinsurance(ev, np.zeros(1), S, 1)[0] == 3 * 11500 - 2 * 10500


def test_yearly_cover_and_event_deductible():
    s = {**S, "aggregate": [[2000, 500, 1.0, 100]]}
    assert m.net_of_reinsurance(events(*[(0, 900.)] * 3), np.zeros(1), s, 1)[0] == 2700 - 400


def test_pareto_fit_recovers_known_numbers():
    u = np.random.default_rng(1).random(20000)
    f = m.fit_size(500 / .5 * (u ** -.5 - 1), .95)
    assert f["tail"] == pytest.approx(.5, abs=.03) and f["scale"] == pytest.approx(500, rel=.04)


def test_count_fit():
    assert m.fit_count([2, 2, 2, 3])["size"] is None
    f = m.fit_count([0, 0, 1, 7])
    assert f["mean"] == 2 and f["size"] > 0


def test_var_and_shortfall():
    x = np.arange(1, 101.)
    assert m.var(x, .9) == pytest.approx(90.1) and m.shortfall(x, .9) == 95.5


def test_trend_recovers_growth():
    y = np.arange(2008, 2026)
    assert v.METHODS["trend"](y, np.exp(2 + .05 * (y - 2008)), 2026) == pytest.approx(np.exp(2 + .05 * 18), rel=.01)


def test_simulated_storm_counts_match_the_fit():
    p = v.fit("trend", True)
    assert -1 < p["hurricane"]["share"]["slope"] < 0
    y, ev = m.simulate(p, v.S, 40000, np.random.default_rng(4))
    for k, f in enumerate(m.FAMILIES):
        assert (ev.family == k).sum() / 40000 == pytest.approx(p[f]["count"]["mean"], rel=.04)
    assert (y.net <= y.gross + 1e-6).all()
