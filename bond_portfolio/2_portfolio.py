"""Choose the mix, score it on fresh years, then test whether the answer holds. Rules in docs/METHOD.md."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import mix as x
import storm_years as s

OUT = Path(__file__).resolve().parent / "results"
B = s.load()
PAY, EL = B.pay.values / 100, B.expected_loss.values / 100
CHOOSE, SCORE, DRAWS = 100_000, 200_000, 300
HIGH, WIDE = 1.66, 1.5
NOISE = np.log(1.47) / 1.2816


def score(w, L, el=EL):
    p = L @ w
    return {"pay": PAY @ w, "expected_loss": el @ w, "profit": (PAY - el) @ w, "worst_1pct": x.tail(L, w)[0], "one_in_100": np.quantile(p, .99),
            "chance_of_losing_year": (p > PAY @ w).mean(), "chance_of_any_loss": (p > 1e-6).mean(), "bonds": int((w > 0).sum())}


def main():
    n = len(B)
    L, _, trig = s.world(B, EL, CHOOSE, 1)
    F, cause, _ = s.world(B, EL, SCORE, 2, trig=trig)
    equal = np.full(n, 1 / n)
    cap = x.tail(L, equal)[0]
    chosen = x.rounded(x.best(L, PAY - EL, cap, B), B)
    top = np.zeros(n)
    top[np.argsort(-(PAY - EL))[:10]] = .1
    mixes = {"chosen": chosen, "equal": equal, "ten best paying": top}
    res = {"bonds": n, "limit": cap, "mixes": {k: score(w, F) for k, w in mixes.items()},
           "trigger_check": float(np.abs(F.mean(0) / EL - 1).max())}

    curve, held = [], []
    for c in np.arange(.08, .621, .02):
        w = x.best(L, PAY - EL, c, B)
        if w is not None:
            curve.append({"limit": round(c, 2), **score(w, F)})
            held.append((w * 100).round(2).tolist())
    pd.DataFrame(curve).round(5).to_csv(OUT / "curve.csv", index=False)
    json.dump(held, open(OUT / "curve_mix.json", "w"))

    # what causes the worst years, and what fails together
    blame = {}
    area = np.where(np.isin(B.area, ["National"]), "National", B.area)
    for k, w in mixes.items():
        part = F[x.tail(F, w)[1]] * w
        blame[k] = pd.Series(part.sum(0) / part.sum()).groupby(area).sum().round(4).to_dict()
    res["blame"] = blame
    hit = (F > 0).astype(np.float32)
    given = (hit.T @ hit) / SCORE
    given = given / np.diag(given)[:, None]
    names = list(dict.fromkeys(B.sort_values("area").area))
    g = pd.DataFrame(index=names, columns=names, dtype=float)
    for a in names:
        for b in names:
            v = given[np.ix_(B.area == a, B.area == b)]
            g.loc[a, b] = np.nan if a == b and len(v) == 1 else (v.sum() - (len(v) if a == b else 0)) / (v.size - (len(v) if a == b else 0))
    g.round(4).to_csv(OUT / "fail_together.csv")
    B.assign(chosen=chosen * 100, equal=equal * 100, profit=(PAY - EL) * 100, part_of_worst=(F[x.tail(F, chosen)[1]] * chosen).sum(0) / (F[x.tail(F, chosen)[1]] * chosen).sum()).round(4).to_csv(OUT / "holdings.csv", index=False)

    # named tests: the mix stays fixed
    florida = B.area.values == "Florida"
    storm = EL.copy()
    for f in ("florida_citizens.csv", "louisiana_citizens.csv"):
        for r in pd.read_csv(OUT.parent.parent / "expected_loss/results" / f).itertuples():
            if r.bond in set(B.bond):
                storm[(B.bond == r.bond).values] = r.storm / 100
    tests = {"as built": {}, "every bond's risk 1.66 times lower": {"el": EL / HIGH}, "every bond's risk 1.5 times higher": {"el": EL * WIDE},
             "Florida's risk 1.66 times lower": {"el": np.where(florida, EL / HIGH, EL)}, "storm based risk where we have it": {"el": storm},
             "insurers more alike": {"spread": .25}, "insurers less alike": {"spread": 1.}, "bonds nearly all or nothing": {"ratio": 1.05}, "bonds that lose bit by bit": {"ratio": 2.},
             "no earthquakes in national bonds": {"quake": 0.}, "earthquakes three times as costly for national bonds": {"quake": 3.}, "Northeast storms three times as costly": {"northeast": 3.}, "yearly total, not largest event": {"yearly": True}}
    rows = []
    for k, v in tests.items():
        el = v.pop("el", EL)
        A, _, tr = s.world(B, el, CHOOSE, 1, **v)
        G, _, _ = s.world(B, el, SCORE, 2, trig=tr, **v)
        c, e = score(chosen, G, el), score(equal, G, el)
        again = x.best(A, PAY - el, x.tail(A, equal)[0], B)
        rows.append({"test": k, "chosen_profit": c["profit"], "equal_profit": e["profit"], "chosen_worst": c["worst_1pct"], "equal_worst": e["worst_1pct"],
                     "best_profit_if_chosen_again": (PAY - el) @ again, "same_holdings": np.minimum(chosen, again).sum(), "holds": bool(c["profit"] > e["profit"] and c["worst_1pct"] <= 1.1 * e["worst_1pct"])})
        print(rows[-1], flush=True)
    pd.DataFrame(rows).round(5).to_csv(OUT / "tests.csv", index=False)

    # random errors in the estimate, half of the variance shared by an area
    rng = np.random.default_rng(11)
    X, _ = s.index(B, s.events(50_000, r0 := np.random.default_rng([2026, 4, 9])), 50_000, r0)
    codes = pd.factorize(B.area)[0]
    d = []
    for _ in range(DRAWS):
        el = np.minimum(EL * np.exp(NOISE * np.sqrt(.5) * (rng.standard_normal(codes.max() + 1)[codes] + rng.standard_normal(n)) - NOISE ** 2 / 2), .5)
        G = s.lost(X, s.triggers(X, el))
        d.append([(PAY - el) @ chosen, (PAY - el) @ equal, x.tail(G, chosen)[0], x.tail(G, equal)[0]])
    d = pd.DataFrame(d, columns=["chosen_profit", "equal_profit", "chosen_worst", "equal_worst"])
    d.round(5).to_csv(OUT / "draws.csv", index=False)
    ok = (d.chosen_profit > d.equal_profit) & (d.chosen_worst <= 1.1 * d.equal_worst)
    res["draws"] = {"more_profit": float((d.chosen_profit > d.equal_profit).mean()), "holds": float(ok.mean()), "chosen_profit": d.chosen_profit.quantile([.05, .5, .95]).tolist(),
                    "equal_profit": d.equal_profit.quantile([.05, .5, .95]).tolist(), "extra": (d.chosen_profit - d.equal_profit).quantile([.05, .5, .95]).tolist(),
                    "chosen_worst": d.chosen_worst.quantile([.05, .95]).tolist(), "equal_worst": d.equal_worst.quantile([.05, .95]).tolist()}
    res["break_even_risk"] = float((PAY @ chosen - (PAY - EL) @ equal) / (EL @ chosen))
    json.dump(res, open(OUT / "portfolio.json", "w"), indent=1, default=float)
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
