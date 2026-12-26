"""Second mix, added after the first results: no worse than equal amounts in the worst 1% and the worst 5% of years."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import mix as x
import storm_years as s

OUT = Path(__file__).resolve().parent / "results"
B = pd.read_csv(OUT / "holdings.csv")
PAY, EL, equal, chosen = B.pay.values / 100, B.expected_loss.values / 100, B.equal.values / 100, B.chosen.values / 100
L, _, trig = s.world(B, EL, 100_000, 1)
F, _, _ = s.world(B, EL, 200_000, 2, trig=trig)
steady = x.rounded(x.best(L, PAY - EL, x.tail(L, equal)[0], B, cap5=x.tail(L, equal, .95)[0]), B)


def score(w, G, el):
    p = G @ w
    return {"profit": (PAY - el) @ w, "pay": PAY @ w, "expected_loss": el @ w, "worst_1pct": x.tail(G, w)[0], "worst_5pct": x.tail(G, w, .95)[0], "chance_of_losing_year": (p > PAY @ w).mean(),
            "chance_of_losing_20pct": (p > .2).mean(), "bonds": int((w > 0).sum())}


res = {k: score(w, F, EL) for k, w in {"steadier": steady, "chosen": chosen, "equal": equal}.items()}
fl = (B.area == "Florida").values
tests = {}
for k, (el, o) in {"risk 1.66 times lower": (EL / 1.66, {}), "risk 1.5 times higher": (EL * 1.5, {}), "Florida 1.66 times lower": (np.where(fl, EL / 1.66, EL), {}), "insurers more alike": (EL, {"spread": .25}),
                   "insurers less alike": (EL, {"spread": 1.}), "Northeast three times": (EL, {"northeast": 3.}), "bit by bit": (EL, {"ratio": 2.}), "yearly total": (EL, {"yearly": True})}.items():
    G, _, _ = s.world(B, el, 200_000, 2, trig=s.world(B, el, 100_000, 1, **o)[2], **o)
    a, b = score(steady, G, el), score(equal, G, el)
    tests[k] = {"steadier": [a["profit"], a["worst_1pct"], a["worst_5pct"]], "equal": [b["profit"], b["worst_1pct"], b["worst_5pct"]], "holds": bool(a["profit"] > b["profit"] and a["worst_1pct"] <= 1.1 * b["worst_1pct"] and a["worst_5pct"] <= 1.1 * b["worst_5pct"])}
res["tests"] = tests
B["steadier"] = steady * 100
B.round(4).to_csv(OUT / "holdings.csv", index=False)
json.dump(res, open(OUT / "steadier.json", "w"), indent=1, default=float)
print(json.dumps(res, indent=1, default=float)); print(B[B.steadier > 0][["bond", "area", "pay", "steadier"]].to_string()); print(B.groupby("area").steadier.sum())
