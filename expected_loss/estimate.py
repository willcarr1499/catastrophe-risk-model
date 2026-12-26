"""Expected loss estimates for the SEC bonds. See docs/METHOD.md."""
from pathlib import Path
import numpy as np
import pandas as pd
H = Path(__file__).resolve().parent
B, R2 = .624, .756
SLOPE = R2 / B
day = pd.Timestamp("2026-04-30")
d = pd.read_csv(H / "data/us_bonds_april_2026.csv")


def spread(m, price, mat):
    return m - (price - 1) * 100 / ((pd.to_datetime(mat) - day).dt.days / 365.25)


d["price"] = d.value_thousands / d.principal_held_thousands
d = d[(pd.to_datetime(d.maturity) > "2026-12-26") & (d.hazard_group != "flood") & (d.rate_above_base_pct > 2.5) & (d.price >= .9)].copy()
d["market_spread"] = spread(d.rate_above_base_pct, d.price, d.maturity)
print("bonds", len(d), "spread mean", d.market_spread.mean().round(2), "min", d.market_spread.min().round(2))
d = d[d.market_spread > .5]
sd = np.log(d.market_spread).std()
sd_el = sd * R2 ** .5 / B
noise = sd_el * (1 - R2) ** .5
BUCKET = np.array([.6, 1.5, 2.5, 3.5, 4.5, 5.5, 7.])
SHARE = np.array([18.3, 25.5, 15, 10.8, 8.1, 15.1, 4.1])
SHARE = SHARE / SHARE.sum()
mid_el = np.exp((SHARE * np.log(BUCKET)).sum()) * 2.8 / (SHARE * BUCKET).sum()
mid_s = 6.0 * np.exp(-sd ** 2 / 2)
band = np.exp(1.2816 * noise)
print(f"sd log spread {sd:.2f}, middle risk {mid_el:.2f} at spread {mid_s:.2f}, 80% range x/÷ {band:.2f}")


def risk(s, hurricane=None):
    """Second version: average hurricane effect is taken out of the level, using the share of wind bonds held."""
    x = np.log(s / mid_s)
    if hurricane is not None:
        x = x - .191 * (np.asarray(hurricane, float) - (d.hazard_group != "earthquake").mean())
    return mid_el * np.exp(SLOPE * x)


d["expected_loss_pct"] = risk(d.market_spread)
d["low"], d["high"] = d.expected_loss_pct / band, d.expected_loss_pct * band
d["years_left"] = ((pd.to_datetime(d.maturity) - day).dt.days / 365.25).round(2)
print(d.groupby("hazard_group").agg(n=("bond", "size"), spread=("market_spread", "median"), el=("expected_loss_pct", "median"), low=("low", "median"), high=("high", "median")).round(2))
print("mean estimate", d.expected_loss_pct.mean().round(2), "multiple", (d.market_spread.mean() / d.expected_loss_pct.mean()).round(2))
cut = pd.cut(d.expected_loss_pct, [0, 1, 2, 3, 4, 5, 6, 99]).value_counts(sort=False, normalize=True)
print("C buckets ours", (cut.values * 100).round(1), "ETF", (SHARE * 100).round(1))

a = pd.DataFrame(dict(bond=["Mexico A quake", "Mexico B quake", "Mexico C Atlantic", "Mexico D Pacific"], m=[4.22, 11.22, 13.72, 12.22],
                      price=[21340 / 20958, 7687 / 7616, 16375 / 15817, 7705 / 7236], mat="2028-04-24", hur=[0, 0, 1, 1], published=[.90, 5.84, 5.69, 4.09]))
a["spread"] = spread(a.m, a.price, a.mat)
a["est"], a["est_hurricane"] = risk(a.spread), risk(a.spread, a.hur)
a["low"], a["high"] = a.est / band, a.est * band
a["inside"] = a.published.between(a.low, a.high)
print("\nA\n", a.drop(columns=["m", "price", "mat", "hur"]).round(2).to_string())
miss = lambda e, t: np.exp(np.abs(np.log(np.asarray(e) / np.asarray(t))).mean())
naive = np.full(4, 2.8)
print("typical miss x", miss(a.est, a.published).round(2), "hurricane version", miss(a.est_hurricane, a.published).round(2), "| always 2.8%:", miss(naive, a.published).round(2))

LOSS50, LOSS100 = 8537 * 1.09, 13338 * 1.09
s = np.log(2) / np.log(LOSS100 / LOSS50)
citizens = lambda x: .02 * (np.asarray(x) / LOSS50) ** -s
L, T = np.array([10.59, 21.76, 31.36, 38.32, 72.93, 109.83]), np.array([8.88, 17.13, 26.33, 34.61, 100, 250])
fifty = np.exp(np.interp(np.log(50), np.log(T), np.log(L)))
fund = lambda x: np.exp(-np.interp(np.log(np.asarray(x) / LOSS50 * fifty), np.log(L), np.log(T)))


def layer(curve, start, size, scale=1.):
    x = np.linspace(start, start + size, 201) / scale
    return 100 * curve(x).mean()


e = pd.DataFrame([("Everglades Re II 2025-1 A", 9600, 450), ("Everglades Re II 2025-1 B", 8400, 475), ("Everglades Re II 2025-1 C", 7200, 375), ("Everglades Re II 2025-1 D", 6489, 225),
                  ("Everglades Re II 2024-1 A", 9847, 450), ("Everglades Re II 2024-1 B", 8630, 425), ("Everglades Re II 2024-1 C", 7200, 225)], columns=["bond", "start", "size"])
e["storm"] = [layer(citizens, x, z) for x, z in zip(e.start, e["size"])]
e["storm_low"] = [layer(citizens, x, z, .8) for x, z in zip(e.start, e["size"])]
e["storm_high"] = [layer(citizens, x, z, 1.25) for x, z in zip(e.start, e["size"])]
e["storm_shape2"] = [layer(fund, x, z) for x, z in zip(e.start, e["size"])]
e = e.merge(d[["bond", "market_spread", "expected_loss_pct", "low", "high"]], on="bond")
e["pay_hurricane"] = risk(e.market_spread, np.ones(len(e)))
print("\nB\n", e.round(2).to_string())
print("typical gap x", miss(e.expected_loss_pct, e.storm).round(2), "hurricane version", miss(e.pay_hurricane, e.storm).round(2), "inside", e.storm.between(e.low, e.high).sum())
for f in (1 / B,):  # plain inversion, for comparison only
    p = mid_el * (a.spread / mid_s) ** f
    print("plain inversion on A:", p.round(2).tolist(), miss(p, a.published).round(2))
out = d[["bond", "hazard_group", "maturity", "years_left", "market_spread", "expected_loss_pct", "low", "high"]].round(2)
out.to_csv(H / "results/expected_loss_from_pay.csv", index=False)
e.round(2).to_csv(H / "results/florida_citizens.csv", index=False)
a.round(2).to_csv(H / "results/world_bank_mexico.csv", index=False)
