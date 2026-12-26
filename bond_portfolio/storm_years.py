"""Shared simulated years: every bond meets the same storms, so bonds that fail together show up."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import brentq

HERE = Path(__file__).resolve().parent
Z = np.load(HERE / "data/storm_events.npz")
INFO = json.loads(str(Z["info"]))
STATES = INFO["states"]
SOUTH = "FL TX LA MS AL NC SC GA".split()
QUAKE_RATE, QUAKE_CAP = .5, 200_000.  # events a year above the smallest size, largest insured loss ($ million)
QUAKE_MEAN = 960  # insured loss a year (assumed), about 8% of the $11.6 billion FEMA and USGS give for the West Coast


def quake_smallest():
    """Smallest event of a power law with slope 1 whose yearly average is QUAKE_MEAN."""
    return brentq(lambda s: QUAKE_RATE * s * (1 + np.log(QUAKE_CAP / s)) - QUAKE_MEAN, 1, 5000)


def events(years, rng):
    """For every peril: the year of each event, the loss by state table, the row used, and a size."""
    out = {}
    for f in ("hurricane", "severe", "winter", "wildfire"):
        q, c = INFO[f], INFO[f]["count"]
        n = rng.poisson(rng.gamma(c["size"], c["mean"] / c["size"], years)) if "size" in c else rng.poisson(c["mean"], years)
        row = rng.integers(0, len(Z[f]), n.sum())
        size = np.ones(n.sum())
        if f != "hurricane":
            size = np.minimum(q["level"] + q["scale"] / q["tail"] * (rng.random(n.sum()) ** -q["tail"] - 1), q["cap"]) * q["insured_part"]
        out[f] = np.repeat(np.arange(years), n), Z[f], row, size
    n = rng.poisson(QUAKE_RATE, years)
    ca = np.array([[float(s == "CA") for s in STATES]])
    out["quake"] = np.repeat(np.arange(years), n), ca, np.zeros(n.sum(), int), np.minimum(quake_smallest() / (1 - rng.random(n.sum())), QUAKE_CAP)
    return out


def index(bonds, ev, years, rng, spread=.5, quake=1., northeast=1., yearly=False):
    """Loss index of every bond in every year, plus which event caused most of it (peril, row)."""
    X, cause, done = np.zeros((years, len(bonds)), np.float32), np.zeros((years, len(bonds)), np.int8), {}
    perils = list(ev)
    region = np.array([northeast if s not in SOUTH else 1. for s in STATES])
    noise = {i: {f: np.exp(spread * rng.standard_normal(len(ev[f][0])) - spread ** 2 / 2) for f in ev} for i in bonds.issuer.unique()}
    for j, b in enumerate(bonds.itertuples()):
        key = (b.issuer, b.states, b.perils)
        if key in done:
            X[:, j], cause[:, j] = X[:, done[key]], cause[:, done[key]]
            continue
        done[key] = j
        w = np.ones(len(STATES)) if b.states == "US" else np.array([float(s in b.states.split()) for s in STATES])
        top = np.zeros(years)
        for f in b.perils.split():
            y, table, row, size = ev[f]
            loss = (table @ (w * region if f == "hurricane" else w))[row] * size * noise[b.issuer][f]
            if f == "quake" and b.states == "US":
                loss = loss * quake
            big = np.zeros(years)
            np.maximum.at(big, y, loss)
            cause[big > top, j] = perils.index(f)
            top = np.maximum(top, big)
            X[:, j] = X[:, j] + np.bincount(y, loss, years) if yearly else np.maximum(X[:, j], big)
    return X, cause


def triggers(X, expected, ratio=1.25):
    """Start and end of each bond's layer (assumed), so that simulated risk matches the estimate."""
    out = np.zeros((X.shape[1], 2))
    for j in range(X.shape[1]):
        x = np.sort(X[:, j].astype(float))
        a = x[int(len(x) * (1 - expected[j] * ratio))]
        over = x[x > a] - a
        f = lambda lw: np.minimum(over / np.exp(lw), 1).sum() / len(x) - expected[j]
        lo, hi = np.log(max(over.min(), 1e-6)), np.log(over.max() * 1000)
        out[j] = a, a + np.exp(brentq(f, lo, hi) if f(lo) > 0 else lo)
    return out


def lost(X, trig):
    return np.clip((X - trig[:, 0]) / (trig[:, 1] - trig[:, 0]), 0, 1).astype(np.float32)


def world(bonds, expected, years, seed, trig=None, ratio=1.25, **k):
    rng = np.random.default_rng([2026, 4, seed])
    X, cause = index(bonds, events(years, rng), years, rng, **k)
    trig = triggers(X, expected, ratio) if trig is None else trig
    return lost(X, trig), cause, trig


def load():
    return pd.read_csv(HERE / "data/bonds.csv")
