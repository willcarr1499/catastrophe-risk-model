import pandas as pd
import backtest as b
from conftest import ROOT

H = pd.read_csv(ROOT / "backtest/results/bonds.csv")
P = pd.read_csv(ROOT / "backtest/results/periods.csv")


def test_storms_after_the_date_are_never_used():
    saved = b.s.Z, dict(b.s.INFO["hurricane"])
    try:
        for day in b.DATES[:-1]:
            info = b.as_of(day)
            assert info["last_season"] <= int(day[:4]) and info["tracks"] == (b.SEASON <= info["last_season"]).sum()
            assert len(b.s.Z["hurricane"]) == 100 * info["tracks"]
    finally:
        b.s.Z, b.s.INFO["hurricane"] = saved


def test_mixes_follow_the_limits():
    for _, h in H.groupby("start"):
        assert abs(h.chosen.sum() - 1) < 1e-6 and h.chosen.max() <= .1 + 1e-9
        assert h.groupby("issuer").chosen.sum().max() <= .2 + 1e-9


def test_returns_by_hand():
    h = H[(H.start == "2024-04-30") & (H.bond == "Integrity Re 2024-1 D")].iloc[0]
    years = 184 / 365.25
    assert abs(h.earned - (.23 * years + 5793821 / 8948000 - 845610 / 852000) / (845610 / 852000)) < 1e-4
    for r in P.itertuples():
        g = H[H.start == r.start]
        assert abs(g.chosen @ g.earned - r.chosen) < 1e-4 and abs(g.earned.mean() - r.equal) < 1e-4


def test_prices_look_like_prices():
    for day in b.DATES:
        p = b.prices(day)
        assert p.price.between(0, 1.2).all() and (p.margin <= 26).all()
