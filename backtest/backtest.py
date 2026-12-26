"""Choose the mix at each past date with what was known then, then measure what the bonds really earned. Rules in docs/METHOD.md."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "bond_portfolio"), str(HERE)]
import mix as x  # noqa: E402
import storm_years as s  # noqa: E402
from areas import area, issuer  # noqa: E402

DATES = ["2021-10-31", "2023-04-30", "2023-10-31", "2024-04-30", "2024-10-31", "2025-04-30", "2025-10-31", "2026-04-30"]
FULL = s.Z
SEASON = np.array([int(str(i)[4:8]) for i in FULL["ids"]])


def prices(day):
    if day == "2026-04-30":
        t = pd.read_csv(HERE.parent / "expected_loss/data/us_bonds_april_2026.csv")
        t = t[t.hazard_group.isin(["earthquake", "multiple", "wind"])]
        t = pd.DataFrame({"hazard": t.hazard_group.map({"earthquake": "E", "multiple": "M", "wind": "W"}), "bond": t.bond.str.replace("Metrocat", "MetroCat"),
                          "margin": t.rate_above_base_pct, "maturity": t.maturity, "principal": t.principal_held_thousands, "value": t.value_thousands})
    else:
        t = pd.read_csv(HERE / f"data/{day}.txt", sep="|", names=["hazard", "bond", "margin", "maturity", "principal", "value"])
    assert t.bond.is_unique, t.bond[t.bond.duplicated()].tolist()
    t["maturity"], t["price"] = pd.to_datetime(t.maturity), t.value / t.principal
    return t.set_index("bond")


def usable(day, end):
    t = prices(day)
    years = (t.maturity - pd.Timestamp(day)).dt.days / 365.25
    t["pay"] = t.margin - (t.price - 1) * 100 / years
    t["area_info"] = [area(b, h) for b, h in zip(t.index, t.hazard)]
    k = t[(t.price >= .9) & (t.margin > 2.5) & (t.maturity >= pd.Timestamp(end)) & t.area_info.notna() & (t.pay > .5)].copy()
    k["area"], k["states"], k["perils"] = zip(*k.area_info)
    k["issuer"] = [issuer(b) for b in k.index]
    k["expected_loss"] = 1.37 * (k.pay / 6.35) ** 1.21
    return k.drop(columns="area_info").reset_index()


def as_of(day):
    """Storm model with hurricanes only up to that date."""
    last = int(day[:4]) - (day[5:7] == "04")
    known = SEASON <= last
    n = np.array([(SEASON == y).sum() for y in range(last - 20, last + 1)])
    mean, var = n.mean(), n.var(ddof=1)
    s.INFO["hurricane"]["count"] = {"mean": mean, "size": mean ** 2 / (var - mean)} if var > mean else {"mean": mean}
    s.Z = {**{f: FULL[f] for f in ("severe", "winter", "wildfire")}, "hurricane": FULL["hurricane"][np.repeat(known, 100)]}
    return {"last_season": last, "tracks": int(known.sum()), "storms_a_year": round(float(mean), 2)}


def main():
    assert len(FULL["hurricane"]) == 100 * len(SEASON)
    out, held = [], []
    for i, (day, end) in enumerate(zip(DATES[:-1], DATES[1:])):
        b, later = usable(day, end), prices(end)
        years = (pd.Timestamp(end) - pd.Timestamp(day)).days / 365.25
        info, n = as_of(day), len(b)
        pay, el = b.pay.values / 100, b.expected_loss.values / 100
        L, _, _ = s.world(b, el, 100_000, 10 + i)
        equal = np.full(n, 1 / n)
        cap = x.tail(L, equal)[0]
        chosen = x.rounded(x.best(L, pay - el, cap, b), b)
        top = np.zeros(n)
        top[np.argsort(-(pay - el))[:10]] = .1
        scaled = top * min(1, cap / x.tail(L, top)[0])
        last = b.bond.map(later.price)
        gone = last.isna().values
        b["end_price"] = last
        coupon = b.margin.values / 100 * years
        def earned(fill):
            return (coupon * (fill != "lost" or ~gone) + np.where(gone, {"sold": b.price, "par": 1., "lost": 0.}[fill], last) - b.price) / b.price
        got = {f: np.asarray(earned(f), float) for f in ("sold", "par", "lost")}
        mixes = {"chosen": chosen, "equal": equal, "ten_best": top, "ten_best_scaled": scaled}
        row = {"start": day, "end": end, "years": round(years, 2), "bonds": n, "missing": int(gone.sum()), **info, "worst_case_limit": cap}
        for k, w in mixes.items():
            row |= {k: w @ got["sold"], k + "_par": w @ got["par"], k + "_lost": w @ got["lost"], k + "_expected": (pay - el) @ w * years, k + "_missing": w[gone].sum()}
        out.append(row)
        held.append(b.assign(start=day, end=end, chosen=chosen, ten_best=top, equal=equal, earned=got["sold"], missing=gone))
        print(day, end, n, "chosen", round(row["chosen"] * 100, 2), "equal", round(row["equal"] * 100, 2), "ten", round(row["ten_best"] * 100, 2), "scaled", round(row["ten_best_scaled"] * 100, 2), "gone", b.bond[gone].tolist(), flush=True)
    r = pd.DataFrame(out)
    r.round(5).to_csv(HERE / "results/periods.csv", index=False)
    pd.concat(held).round(6).to_csv(HERE / "results/bonds.csv", index=False)
    ways = ["chosen", "equal", "ten_best", "ten_best_scaled"]
    res = {"total": {k: float(r[k].sum()) for k in ways}, "total_par": {k: float(r[k + "_par"].sum()) for k in ways}, "total_lost": {k: float(r[k + "_lost"].sum()) for k in ways},
           "expected": {k: float(r[k + "_expected"].sum()) for k in ways}, "worst": {k: float(r[k].min()) for k in ways},
           "periods_won": int((r.chosen > r.equal).sum()), "periods": len(r), "total_20_or_more_bonds": {k: float(r[k][r.bonds >= 20].sum()) for k in ways}, "years": float(r.years.sum())}
    res["fair"] = bool((r.bonds >= 20).sum() >= 4)
    res["passes"] = bool(res["total"]["chosen"] > res["total"]["equal"] and res["periods_won"] > len(r) / 2)
    json.dump(res, open(HERE / "results/summary.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
