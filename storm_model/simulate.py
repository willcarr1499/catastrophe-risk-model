"""Simulate 200,000 storm years for Allstate, with 500 refits on resampled history for the uncertainty range.

Writes results/. Every earlier version of the model is run beside the final one, so each change can be judged."""
import json
from multiprocessing import Pool
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import kstest

import model as m

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"

DATA = m.load()
S, CAT, ANNUAL, EVENTS, PRICE = DATA
E2 = pd.read_csv(HERE / "data/allstate_hurricanes.csv")
LIB = pd.read_csv(HERE / "data/storm_library.csv.gz")
LOC = json.loads((HERE / "data/storm_library.json").read_text())
STORMS = pd.read_csv(HERE / "data/storms_a_year.csv").storms.values
LEVELS = (.90, .95, .99, .996)
YEARS, REFITS, REFIT_YEARS = 200_000, 500, 20_000
FINAL, TRACKS = "final model", "storm tracks over home values"


def trend(years, counts, to):
    """Poisson straight line on the log scale."""
    x = np.asarray(years) - np.mean(years)
    r = minimize(lambda p: (np.exp(p[0] + p[1] * x) - counts * (p[0] + p[1] * x)).sum(), [np.log(np.mean(counts)), 0], method="Nelder-Mead", options={"xatol": 1e-6, "fatol": 1e-8})
    return float(np.exp(r.x[0] + r.x[1] * (to - np.mean(years))))


METHODS = {"all years": lambda y, c, to: c.mean(), "last five years": lambda y, c, to: c[-5:].mean(), "trend": trend}


def severe_counts():
    c = m.trend(CAT, S, PRICE)
    return c[c.family == "severe"].groupby("year").size().reindex(range(2008, 2026), fill_value=0)


def count_test():
    c = severe_counts()
    rows = [{"year": y, "actual": c[y], **{k: f(np.arange(2008, y), c.loc[:y - 1].values, y) for k, f in METHODS.items()}} for y in range(2015, 2026)]
    t = pd.DataFrame(rows)
    return t, {k: float((t[k] - t.actual).abs().mean()) for k in METHODS}


def florida_test():
    """Left out error over all 17 storms, one part for all against a separate part for Florida."""
    x = np.log(E2.allstate_gross / E2.national_cost).values
    f = E2.florida.values == 1
    err = {"together": [], "florida apart": []}
    for i in range(len(x)):
        k = np.arange(len(x)) != i
        err["together"].append(x[i] - x[k].mean())
        err["florida apart"].append(x[i] - x[k & (f == f[i])].mean())
    return {k: float(np.sqrt(np.mean(np.square(v)))) for k, v in err.items()}


def today(e):
    """National cost of a past storm in million dollars of 2026, with growth in homes, as the simulation counts it."""
    return e.national_cost * e.year.map(PRICE) / PRICE[2026] * (1 + S["growth"]) ** (2026 - e.year)


def size_test():
    """Outside Florida: is Allstate's part better predicted with a slope on storm size, or on year?"""
    o = E2[E2.florida == 0]
    y = np.log(o.allstate_gross / o.national_cost).values
    out = {}
    for name, x in {"none": None, "size": np.log(today(o)).values, "year": o.year.values - 2026.}.items():
        err = []
        for i in range(len(y)):
            k = np.arange(len(y)) != i
            err.append(y[i] - (y[k].mean() if x is None else np.polyval(np.polyfit(x[k], y[k], 1), x[i])))
        out[name] = float(np.sqrt(np.mean(np.square(err))))
    return out


def fit(method, apart, rng=None, parts=("shares", "size", "counts")):
    p = m.fit(*DATA, rng)
    pick = (lambda a: a[rng.integers(0, len(a), len(a))]) if rng is not None else (lambda a: a)

    def part(x):
        x = np.log(x.allstate_gross / x.national_cost).values
        z = pick(x)
        while z.std() == 0:
            z = pick(x)
        return {"mu": z.mean(), "sd": z.std(ddof=1)}
    if "shares" in parts:
        q = p["hurricane"]
        if apart:
            q["share"], q["share_florida"] = part(E2[E2.florida == 0]), part(E2[E2.florida == 1])
        else:
            q["share"] = part(E2)
        if "size" in parts:
            o = E2[E2.florida == 0]
            x, z = np.log(today(o)).values, np.log(o.allstate_gross / o.national_cost).values
            i = pick(np.arange(len(o)))
            while len(set(i)) < 5:
                i = pick(np.arange(len(o)))
            c = np.polyfit(x[i], z[i], 1)
            q["share"] = {"mu": c[1], "slope": c[0], "sd": np.sqrt(np.square(z[i] - np.polyval(c, x[i])).sum() / (len(i) - 2))}
        known = E2[(E2.year >= 2014) & ~E2.event.str.contains(" ")]
        ev = pd.concat([known[["event", "year", "allstate_gross"]].assign(kind="hurricane"), EVENTS[EVENTS.kind == "wildfire"]])
        if "slope" in q["share"]:  # listed storms without a published loss use the part for a typical storm
            q["share"]["typical"] = q["share"]["mu"] + q["share"]["slope"] * np.log(9000)
        left = pick(m.leftover(S, m.trend(CAT, S, PRICE), ANNUAL, ev, PRICE, p, dict(zip(known.event, known.year))).values)
        mu, v = left.mean(), left.var(ddof=1)
        sd2 = np.log(1 + v / mu ** 2)
        p["smaller"] = {"mu": np.log(mu) - sd2 / 2, "sd": np.sqrt(sd2)}
    if "counts" in parts:
        c = severe_counts()
        yrs = pick(np.arange(len(c)))
        yrs.sort()
        new = METHODS[method](c.index.values[yrs], c.values[yrs], 2026)
        q = p["severe"]["count"]
        q["mean"] = new
    return p


def location_events(years, rng):
    """Hurricane losses from replayed tracks. Florida and other damage of one storm become two rows, joined again for reinsurance."""
    c = m.fit_count(STORMS)
    n = rng.poisson(rng.gamma(c["size"], c["mean"] / c["size"], years)) if c["size"] else rng.poisson(c["mean"], years)
    lib = LIB[LIB.replay >= 0]
    k = rng.integers(0, len(lib), n.sum())
    z1, z2 = rng.standard_normal((2, n.sum()))
    other = lib.other.values[k] * LOC["money_2026"] * np.exp(LOC["log_multiplier_other"] + LOC["spread_other"] * z1)
    fl = lib.florida.values[k] * LOC["money_2026"] * np.exp(LOC["log_multiplier_florida"] + LOC["spread_florida"] * z2)
    return pd.DataFrame({"year": np.repeat(np.arange(years), n), "loss": other + fl, "florida_part": fl, "family": 0})


def summary(y, ev, years):
    r = {"average": y.net.mean(), "average_gross": y.gross.mean()}
    for q in LEVELS:
        r[f"var_{q}"], r[f"es_{q}"] = m.var(y.net, q), m.shortfall(y.net, q)
    r["gross_var_0.99"] = m.var(y.gross, .99)
    e = ev[ev.family.isin([0, 2])]
    r["hurricane_and_fire_1_in_100"] = m.var(m.net_of_reinsurance(e, np.zeros(years), {**S, "aggregate": []}, years), .99)
    return r


def history(y):
    r = (ANNUAL.cat_losses / ANNUAL.premiums).values * S["premium"]
    place = np.array([((y.gross if a < 2006 else y.net) < v).mean() for a, v in zip(ANNUAL.year, r)])
    return {"years_above_1_in_10": int((place > .9).sum()), "ks_p": float(kstest(place, "uniform").pvalue), "average_place": float(place.mean())}


def refit(job):
    seed, method, apart = job
    rng = np.random.default_rng([12, seed])
    y, ev = m.simulate(fit(method, apart, rng), S, REFIT_YEARS, rng)
    return summary(y, ev, REFIT_YEARS)


def variant(job):
    name, method, apart, parts = job
    rng = np.random.default_rng(2026)
    p = fit(method, apart, None, parts)
    y, ev = m.simulate(p, S, YEARS, rng)
    if name == TRACKS:
        ev = ev[ev.family != 0]
        hur = location_events(YEARS, rng)
        small = y.smaller.values
        both = pd.concat([ev, hur])
        y = pd.DataFrame({"gross": np.bincount(both.year, both.loss, YEARS) + small, "smaller": small, "net": m.net_of_reinsurance(both, small, S, YEARS)})
        return name, summary(y, both, YEARS), history(y), None
    return name, summary(y, ev, YEARS), history(y), y if name == FINAL else None


if __name__ == "__main__":
    ct, cs = count_test()
    ct.round(2).to_csv(OUT / "count_test.csv", index=False)
    method, fs = min(cs, key=cs.get), florida_test()
    apart = fs["florida apart"] < fs["together"]
    jobs = [("first version", method, apart, ()), ("hurricane data only", method, apart, ("shares",)), ("storm counts only", method, apart, ("counts",)),
            ("data and counts", method, apart, ("shares", "counts")), (FINAL, method, apart, ("shares", "size", "counts")), (TRACKS, method, apart, ("shares", "size", "counts"))]
    with Pool(4) as pool:
        res = pool.map(variant, jobs, chunksize=1)
        spread = pd.DataFrame(pool.map(refit, [(i, method, apart) for i in range(REFITS)], chunksize=10))
    table = pd.DataFrame({r[0]: {**r[1], **r[2]} for r in res})
    table["low"], table["high"] = spread.quantile(.05), spread.quantile(.95)
    table.round(4).to_csv(OUT / "compare.csv")
    y = next(r[3] for r in res if r[0] == FINAL)
    q = np.r_[np.linspace(.5, .9, 41), np.linspace(.901, .999, 99)]
    pd.DataFrame({"chance_of_more": 1 - q, "gross": np.quantile(y.gross, q), "net": np.quantile(y.net, q)}).round(5).to_csv(OUT / "loss_curve.csv", index=False)
    edges = np.r_[np.arange(0, 20001, 500), np.inf]
    pd.DataFrame({"from": edges[:-1], "to": edges[1:], "years": np.histogram(y.net, edges)[0]}).to_csv(OUT / "loss_histogram.csv", index=False)
    p = fit(method, apart)
    info = {"count_error": cs, "count_method": method, "severe_a_year": {k: float(f(severe_counts().index.values, severe_counts().values, 2026)) for k, f in METHODS.items()},
            "florida_error": fs, "size_error": size_test(), "florida_apart": bool(apart), "hurricane_part": {k: p["hurricane"].get(k) for k in ("share", "share_florida")}, "smaller": p["smaller"],
            "simulation_error_var_99": float(np.quantile(y.net.values.reshape(10, -1), .99, axis=1).std(ddof=1) / 10 ** .5)}
    json.dump(info, open(OUT / "choices.json", "w"), indent=1, default=float)
    r = table[FINAL]
    print(table.round(0).to_string())
    print(f"\n1 in 100 year after reinsurance: ${r['var_0.99'] / 1000:.1f} billion (90% range ${table.low['var_0.99'] / 1000:.2f} to ${table.high['var_0.99'] / 1000:.2f} billion). "
          f"Average of the worst 1%: ${r['es_0.99'] / 1000:.1f} billion. Average year: ${r.average / 1000:.1f} billion.")
