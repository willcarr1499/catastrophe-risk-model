"""The numbers on the front page must be the ones the code produced."""
import json
import re
import numpy as np
import pandas as pd
from conftest import ROOT

README = (ROOT / "README.md").read_text(encoding="utf-8").replace("**", "")
load = lambda f: json.loads((ROOT / f).read_text())


def test_storm_year():
    t = pd.read_csv(ROOT / "storm_model/results/compare.csv", index_col=0).loc["var_0.99"] / 1000
    assert f"About ${t['final model']:.1f} billion after reinsurance" in README
    assert f"${t.low:.2f} to ${t.high:.2f} billion" in README
    assert f"the estimate is ${t['data and counts']:.1f} billion" in README
    assert f"${t['first version']:.0f} to ${t['storm tracks over home values']:.0f} billion" in README


def test_portfolio():
    r = load("bond_portfolio/results/portfolio.json")["mixes"]
    c, e = r["chosen"], r["equal"]
    assert f"A {c['bonds']} bond mix with ${c['profit'] * 100:.1f} million a year in expected profit, against ${e['profit'] * 100:.1f} million" in README
    assert abs(c["worst_1pct"] / e["worst_1pct"] - 1) < .05
    s = load("bond_portfolio/results/steadier.json")
    assert f"a {s['chosen']['chance_of_losing_20pct']:.0%} chance of losing over $20 million, against {s['equal']['chance_of_losing_20pct']:.0%}" in README
    t = pd.read_csv(ROOT / "bond_portfolio/results/tests.csv").iloc[1:]  # the first row is the mix as built
    assert f"passed {t.holds.sum()} of {len(t)} stress tests" in README


def test_backtest():
    r = load("backtest/results/summary.json")
    a, b = (r["total"][k] * 100 / r["years"] for k in ("chosen", "equal"))
    assert r["passes"] and r["periods_won"] == r["periods"] and f"all {r['periods']} periods" in README
    assert f"about ${a:.1f} million a year against ${b:.1f} million" in README


def test_preview():
    r = load("earnings_preview/results/summary.json")
    assert f"{r['preview_against_usual']['lower_by']:.0%} lower" in README


def test_florida_gap():
    t = pd.read_csv(ROOT / "expected_loss/results/florida_citizens.csv")
    gap = np.exp(np.log(t.expected_loss_pct / t.storm).mean())
    assert len(t) == 7 and f"about {gap:.1f} times the storm based figures for seven" in README


def test_every_linked_page_exists():
    for link in re.findall(r'(?:\]\(|src(?:set)?=")(?!http)([^)"]+)', README):
        assert (ROOT / link).exists(), link


def test_storm_chart_uses_the_same_simulation():
    h = pd.read_csv(ROOT / "storm_model/results/loss_histogram.csv")
    assert h.years.sum() == 200_000
    share = h.years[h["from"] >= 9000].sum() / 200_000  # just above the 1 in 100 year loss of $8,950 million
    assert .008 < share <= .01
