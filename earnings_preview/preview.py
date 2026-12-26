"""Estimate Allstate's catastrophe loss for a quarter just before the quarter ends, using only what was public by then.

Allstate announces most months about three weeks after they end, so two of three months are known. The last month is
the usual loss for the season plus how unusual that month's storms were. Every quarter is estimated from earlier ones only.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SILENT = 75.  # million dollars for a month with no announcement, half of the $150 million announcement level
FIRST, EXAM = 8, "2019Q1"  # quarters needed to learn from, first quarter scored


def load():
    t = pd.read_csv(HERE / "data/allstate_quarters.csv")
    m = pd.read_csv(HERE / "data/allstate_monthly.csv").set_index("quarter")
    # the quarter to date when it was given, otherwise the two months
    t["known"] = t.quarter.map(m.announced.fillna(m.month1.fillna(SILENT) + m.month2.fillna(SILENT)))
    t["season"] = t.quarter.str[-1]
    t["storms_only"] = t.cat_losses - t.fires  # wildfires are not in the storm inputs
    t["scale"] = t.premiums.ffill().shift(1).fillna(t.premiums.bfill())  # latest premiums known at the time
    t["known_shares"] = t.shares.ffill().shift(1).fillna(t.shares)
    t["rate"] = t.storms_only / t.scale  # losses per premium dollar, so growth does not distort them
    return t


def usual(past, season, column):
    return past[past.season == season][column].mean()


def last_month(past, now):
    """Usual loss in the last month of this season, pulled toward a third of the usual quarter while there are few years."""
    p = past[(past.season == now.season) & past.known.notna()]
    left = (p.cat_losses - p.known) / p.scale
    return (left.sum() + 2 * usual(past, now.season, "rate") / 3) / (len(left) + 2) * now.scale


def storm_slope(past):
    """How much an unusual storm season adds to losses."""
    x = past.storm_input - past.groupby("season").storm_input.transform("mean")
    y = past.rate - past.groupby("season").rate.transform("mean")
    return max((x * y).sum() / (x * x).sum(), 0)


def estimate(past, now):
    base = usual(past, now.season, "rate")
    out = {"usual": base * now.scale}
    if pd.notna(now.known):
        out["announced"] = now.known + last_month(past, now)
        extra = storm_slope(past) * (now.storm_input_last_month - usual(past, now.season, "storm_input_last_month"))
        out["preview"] = max(out["announced"] + (max(base + extra, 0) - max(base, 0)) * now.scale, now.known)
    return out


def luck(miss, other, draws=20000):
    """Odds of an improvement this large if both methods were equally good: swap them at random, quarter by quarter."""
    d = np.asarray(other) - np.asarray(miss)
    signs = np.random.default_rng(7).choice([-1, 1], (draws, len(d)))
    return float((1 + ((signs * d).mean(1) >= d.mean() - 1e-12).sum()) / (draws + 1))


def main():
    t = load()
    t = t.join(pd.DataFrame({i: estimate(t.iloc[:i], t.iloc[i]) for i in range(FIRST, len(t))}).T)
    t["low"], t["high"] = np.nan, np.nan
    miss = (t.cat_losses - t.preview) / t.scale
    for i in t.index:  # middle 80% of the preview's own earlier misses
        old = miss[:i].dropna()
        if len(old) >= 8 and pd.notna(t.preview[i]):
            t.loc[i, ["low", "high"]] = [max(0, t.preview[i] + old.quantile(q) * t.scale[i]) for q in (.1, .9)]
    keep = ["quarter", "cat_losses", "usual", "announced", "preview", "low", "high", "known_shares", "scale"]
    t[keep].round(4).to_csv(HERE / "results/quarters.csv", index=False)
    x = t[(t.quarter >= EXAM) & t.cat_losses.notna()]
    gap = {k: (x[k] - x.cat_losses).abs() for k in ("usual", "announced", "preview")}
    res = {"quarters": len(x), "average_miss": {k: float(v.mean()) for k, v in gap.items()}, "average_miss_per_share": {k: float(.79 * (v / x.known_shares).mean()) for k, v in gap.items()},
           "preview_against_usual": {"lower_by": float(1 - gap["preview"].mean() / gap["usual"].mean()), "odds_of_luck": luck(gap["preview"] / x.scale, gap["usual"] / x.scale)},
           "preview_against_announced": {"odds_of_luck": luck(gap["preview"] / x.scale, gap["announced"] / x.scale)},
           "inside_80_percent_range": float(x.cat_losses.between(x.low, x.high)[x.low.notna()].mean()), "within_25_percent": int((gap["preview"] <= .25 * x.cat_losses).sum())}
    json.dump(res, open(HERE / "results/summary.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
