"""Turn the replayed tracks and the disaster records into the storm file the bond portfolio draws from."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "storm_model"))
import model as m  # noqa: E402
import simulate as v  # noqa: E402

LIB = np.load(HERE / "data/tracks_by_state.npz")
STATES = [str(s) for s in LIB["states"]]
AT = {s: i for i, s in enumerate(STATES)}
HOMES, PRICE = LIB["homes"], v.PRICE
TO_2026 = lambda year: PRICE[year] / PRICE[2026] * 1.015 ** (2026 - year)
INSURED = {"severe": .75, "winter": .75, "wildfire": .70}
REGIONS = {"Florida": ["FL"], "Texas": ["TX"], "Gulf coast": ["LA", "MS", "AL"], "Carolinas and Georgia": ["NC", "SC", "GA"]}
REGION = np.full(len(STATES), 4)
for r, s in enumerate(REGIONS.values()):
    REGION[[AT[x] for x in s]] = r


def region_scales():
    """Modelled damage to privately insured dollars, one factor per region, from recorded storm costs since 1980."""
    p = pd.read_csv(ROOT / "bond_portfolio/data/past_storms.csv")
    p["today"] = (p.insured_2025 - p.flood_program_2025.fillna(0)) * PRICE[2025] / PRICE[2026] * 1.015 ** (2026 - p.year)
    n = pd.read_csv(HERE / "data/noaa_billion_dollar_events.csv", skiprows=2)
    n = n[n.Disaster == "Tropical Cyclone"]
    n["year"] = n["Begin Date"].astype(str).str[:4].astype(int)
    n["word"] = n.Name.str.extract(r"(?:Hurricane|Storm) (\w+)")[0]
    rows = []
    for i, (sid, name) in enumerate(zip(LIB["ids"], LIB["names"])):
        year, d = int(sid[4:]), LIB["damage"][i, 0]
        hit = n[(n.year == year) & (n.word == name)]
        if len(hit) and d.sum() > 0:
            rows.append((name, year, hit["Unadjusted Cost"].iloc[0] * TO_2026(year), d.sum(), np.bincount(REGION, d, 5).argmax()))
    t = pd.DataFrame(rows, columns=["name", "year", "cost", "index", "region"])
    known = p.merge(t, on=["name", "year"])
    part = float((known.today / known.cost).median())
    t["ratio"] = t.cost * part / t["index"]
    return np.exp(np.log(t.ratio).groupby(t.region).median().reindex(range(5)).values)


def templates():
    """How each past storm splits over the states it hit, by home value. Costly western fires all go to California."""
    e = pd.read_csv(HERE / "data/billion_dollar_events_by_state.csv").dropna(subset=["states"])
    out = {}
    for f in ("severe", "winter"):
        d = e[(e.family == f) & (e.begin >= ("2008" if f == "severe" else "1980")) & ~e.name.str.contains("Freeze")]
        t = np.array([[HOMES[i] * (s in st.split()) for i, s in enumerate(STATES)] for st in d.states])
        out[f] = t[t.sum(1) > 0] / t[t.sum(1) > 0].sum(1, keepdims=True)
    fire = np.zeros((1, len(STATES)))
    fire[0, AT["CA"]] = 1
    return {**out, "wildfire": fire}


if __name__ == "__main__":
    scales, shapes = region_scales(), templates()
    fit, storms = v.fit("trend", True), m.fit_count(v.STORMS)
    damage = (LIB["damage"].reshape(-1, len(STATES)) * scales[REGION].astype(np.float32)).reshape(LIB["damage"].shape)
    count = lambda c: {k: float(x) for k, x in c.items() if x}
    info = {"money": "million 2026 dollars, privately insured, today's homes", "states": STATES, "hurricane": {"count": count(storms)},
            "region_scales": dict(zip([*REGIONS, "Northeast and other"], scales.round(4).tolist()))}
    arrays = {"hurricane": damage[:, 1:].reshape(-1, len(STATES)).round(2).astype(np.float32), "hurricane_real": damage[:, 0].round(2).astype(np.float32), "ids": LIB["ids"], "names": LIB["names"]}
    for f in shapes:
        q = fit[f]
        info[f] = {"count": count(q["count"]), "level": float(q["level"]), "tail": q["size"]["tail"], "scale": q["size"]["scale"], "cap": q["cap"], "insured_part": INSURED[f]}
        arrays[f] = shapes[f].astype(np.float32)
    np.savez_compressed(ROOT / "bond_portfolio/data/storm_events.npz", info=np.array(json.dumps(info)), **arrays)
    print(json.dumps({k: x for k, x in info.items() if k != "states"}, indent=1))
