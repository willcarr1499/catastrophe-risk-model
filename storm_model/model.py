"""Allstate's catastrophe loss in a simulated year: count storms, size them, take Allstate's part, apply reinsurance.

Money is in millions of 2026 dollars. The reasoning behind each step is in docs/METHOD.md.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
FAMILIES = ("hurricane", "severe", "wildfire", "winter")


def load():
    s = json.loads((HERE / "data/settings.json").read_text())
    cat = pd.read_csv(HERE / "data/catalog.csv")
    annual = pd.read_csv(HERE / "data/allstate_annual.csv")
    events = pd.read_csv(HERE / "data/allstate_events.csv")
    price = pd.read_csv(HERE / "data/price_level.csv").set_index("year").to_2024
    return s, cat, annual, events, price


def trend(cat, s, price):
    """Old costs restated in today's prices, with growth in homes, and only events above the complete level."""
    c = cat.copy()
    c["today"] = c.cost / price[2026] * (1 + s["growth"]) ** (2026 - c.year)
    c["level"] = [1000 / price[2026] * (1 + s["growth"]) ** (2026 - s["start"][f]) for f in c.family]
    first = c.family.map(s["start"])
    return c[(c.today >= c.level) & (c.year >= first) & (c.year <= s["end"])]


def fit_count(counts):
    m, v = np.mean(counts), np.var(counts, ddof=1)
    return {"mean": m, "size": m * m / (v - m) if v > m * 1.0001 else None}


def fit_size(x, max_tail):
    """Generalized Pareto for the amount above the level, by maximum likelihood."""
    x = np.asarray(x, float)
    scale = x.mean()
    y = x / scale

    def cost(p):
        tail, b = p[0], np.exp(p[1])
        if not -.5 < tail <= max_tail:
            return 1e9
        if abs(tail) < 1e-6:
            return len(y) * np.log(b) + y.sum() / b
        z = 1 + tail * y / b
        return 1e9 if z.min() <= 0 else len(y) * np.log(b) + (1 + 1 / tail) * np.log(z).sum()

    r = min((minimize(cost, [t, np.log(1 - min(t, .9))], method="Nelder-Mead") for t in (.1, .6)), key=lambda r: r.fun)
    return {"tail": float(r.x[0]), "scale": float(np.exp(r.x[1]) * scale), "loglik": float(-r.fun - len(y) * np.log(scale))}


def fit(s, cat, annual, events, price, rng=None):
    """Every number the simulation needs. With `rng`, history is resampled first (used for the uncertainty range)."""
    c = trend(cat, s, price)
    pick = (lambda a: a[rng.integers(0, len(a), len(a))]) if rng is not None else (lambda a: a)
    out = {}
    for f in FAMILIES:
        d = c[c.family == f]
        years = pick(np.arange(s["start"][f], s["end"] + 1))
        count = d.groupby("year").size()
        idx = pick(np.arange(len(d)))
        x, level = d.today.values[idx], d.level.iloc[0]
        p = {"level": level, "count": fit_count(count.reindex(years, fill_value=0).values),
             "size": fit_size(x - level, s["max_tail"]), "cap": s["cap"][f]}
        if f in ("hurricane", "wildfire"):
            e = events[events.kind == f]
            logs = pick(np.log((e.allstate_gross / e.national_cost).values))
            while logs.std() == 0:
                logs = pick(np.log((e.allstate_gross / e.national_cost).values))
            p["share"] = {"mu": logs.mean(), "sd": logs.std(ddof=1)}
        else:
            p["share"] = {"values": d.share.values[idx], "sd": s["share_spread"]}
        if f == "hurricane":
            fl, mid = d.florida.values[idx], np.median(x)
            p["florida"] = {"middle": mid, "small": fl[x < mid].mean(), "large": fl[x >= mid].mean()}
        out[f] = p
    left = leftover(s, c, annual, events, price, out)
    out["leftover_by_year"] = left
    left = pick(left.values)
    m, v = left.mean(), left.var(ddof=1)
    sd2 = np.log(1 + v / m ** 2)
    out["smaller"] = {"mu": np.log(m) - sd2 / 2, "sd": np.sqrt(sd2)}
    return out


def leftover(s, c, annual, events, price, p, known=None):
    """2014 to 2025: reported losses per premium dollar that the listed events do not explain."""
    known = known or {"Ida": 2021, "Ian": 2022, "Harvey": 2017, "Helene": 2024}
    gross = events.set_index("event").allstate_gross
    fires = events[events.kind == "wildfire"].set_index("year").allstate_gross
    rate = {}
    for y in range(2014, 2026):
        row = annual[annual.year == y].iloc[0]
        keep = s["retention"] / s["premium"] * row.premiums
        total = 0
        for e in c[c.year == y].itertuples():
            hit = next((k for k, ky in known.items() if ky == y and k in e.name), None)
            if hit:
                bill = gross[hit]
            elif e.family == "wildfire" and y in fires.index:
                bill = fires[y]
            else:
                part = np.exp(p[e.family]["share"].get("typical", p[e.family]["share"]["mu"])) if e.family in ("hurricane", "wildfire") else e.share
                bill = e.cost / price[y] * part
            total += min(bill, keep)
        rate[y] = max(row.cat_losses - total, 0) / row.premiums
    return pd.Series(rate)


def simulate(p, s, years, rng, reinsurance=True):
    """One row per simulated year, plus every simulated event."""
    year, loss, florida, family = [], [], [], []
    for k, f in enumerate(FAMILIES):
        q = p[f]
        m, size = q["count"]["mean"], q["count"]["size"]
        n = rng.poisson(rng.gamma(size, m / size, years)) if size else rng.poisson(m, years)
        total = n.sum()
        u, t, b = rng.random(total), q["size"]["tail"], q["size"]["scale"]
        above = -b * np.log(u) if abs(t) < 1e-6 else b / t * (u ** -t - 1)
        national = np.minimum(q["level"] + above, q["cap"])
        noise = rng.standard_normal(total)
        if "mu" not in q["share"]:
            part = rng.choice(q["share"]["values"], total) * np.exp(q["share"]["sd"] * noise - q["share"]["sd"] ** 2 / 2)
        fl = np.zeros(total, bool)
        if f == "hurricane":
            fl = rng.random(total) < np.where(national < q["florida"]["middle"], q["florida"]["small"], q["florida"]["large"])
        if "mu" in q["share"]:
            own = q.get("share_florida", q["share"])  # the final model gives Florida its own part
            mid = q["share"]["mu"] + q["share"].get("slope", 0) * np.log(national)  # and Allstate a smaller part of bigger storms
            part = np.exp(np.where(fl, own["mu"], mid) + np.where(fl, own["sd"], q["share"]["sd"]) * noise)
        year.append(np.repeat(np.arange(years), n))
        loss.append(national * np.minimum(part, s["max_share"]))
        florida.append(fl)
        family.append(np.full(total, k))
    ev = pd.DataFrame({"year": np.concatenate(year), "loss": np.concatenate(loss),
                       "florida": np.concatenate(florida), "family": np.concatenate(family)})
    small = np.exp(p["smaller"]["mu"] + p["smaller"]["sd"] * rng.standard_normal(years)) * s["premium"]
    gross = np.bincount(ev.year, ev.loss, years) + small
    out = pd.DataFrame({"gross": gross, "smaller": small})
    out["net"] = net_of_reinsurance(ev, small, s, years)
    big = np.zeros(years)
    np.maximum.at(big, ev.year.values, ev.loss.values)
    out["largest"] = big
    return out, ev


def net_of_reinsurance(ev, small, s, years):
    paid = np.clip(ev.loss.values - s["retention"], 0, s["tower"])
    back = np.minimum(np.bincount(ev.year, paid, years), s["uses"] * s["tower"]) * s["placed"]
    kept = np.bincount(ev.year, ev.loss, years) - back
    total = kept + small
    cover = np.zeros(years)
    for attach, limit, placed, deductible in s["aggregate"]:
        off = np.bincount(ev.year, np.minimum(ev.loss, deductible), years) if deductible else 0
        cover += np.clip(total - off - attach, 0, limit) * placed
    return total - cover


def var(x, level):
    return float(np.quantile(x, level))


def shortfall(x, level):
    """Average of the worst (1 - level) of years."""
    x = np.sort(np.asarray(x))
    return float(x[int(np.ceil(len(x) * level)):].mean())
