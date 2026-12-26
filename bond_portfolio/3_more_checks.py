"""Extra comparisons and past storms. Reads the mix from results/holdings.csv."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import mix as x
import storm_years as s

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
B = pd.read_csv(OUT / "holdings.csv")
PAY, EL = B.pay.values / 100, B.expected_loss.values / 100
chosen, equal = B.chosen.values / 100, B.equal.values / 100
top = np.zeros(len(B))
top[np.argsort(-(PAY - EL))[:10]] = .1
L, _, trig = s.world(B, EL, 100_000, 1)
F, _, _ = s.world(B, EL, 200_000, 2, trig=trig)
res = {}
names = {"chosen": chosen, "equal": equal, "ten best paying": top}
res["worst_5pct"] = {k: x.tail(F, w, .95)[0] for k, w in names.items()}
res["chance_of_losing_20pct"] = {k: float((F @ w > .2).mean()) for k, w in names.items()}
# the ten best paying bonds with part of the money left in Treasury bills, at the chosen mix's worst case
part = x.tail(F, chosen)[0] / x.tail(F, top)[0]
res["ten_best_with_cash"] = {"invested": part, "profit": float(part * (PAY - EL) @ top)}

# the Gulf bond without Florida, and bonds with weaker labels added (fresh choice for both mixes)
C = B.copy()
C.loc[C.area == "Gulf coast", "states"] = "TX LA MS AL"
G, _, _ = s.world(C, EL, 200_000, 2, trig=s.world(C, EL, 100_000, 1)[2])
res["gulf_bond_without_florida"] = {k: x.tail(G, w)[0] for k, w in names.items()}
a = pd.read_csv(HERE / "data/all_bonds.csv")
D = a[a.left_out.isna() | (a.left_out == "weaker label")].reset_index(drop=True)
p, e = D.pay.values / 100, D.expected_loss.values / 100
A, _, t = s.world(D, e, 100_000, 1)
H, _, _ = s.world(D, e, 200_000, 2, trig=t)
q = np.full(len(D), 1 / len(D))
w = x.best(A, p - e, x.tail(A, q)[0], D)
res["with_weaker_labels"] = {"bonds": len(D), "chosen_profit": float((p - e) @ w), "equal_profit": float((p - e) @ q), "chosen_worst": x.tail(H, w)[0], "equal_worst": x.tail(H, q)[0]}

# past storms, on their real tracks, scaled to published insured losses where known
P = pd.read_csv(HERE / "data/past_storms.csv").set_index("id")
P["today"] = (P.insured_2025 - P.flood_program_2025.fillna(0)) * 1.03 * 1.015 ** (2026 - P.year)
ids = s.Z["ids"].tolist()


def replay(storms, draws=1000):
    rng = np.random.default_rng(5)
    X = np.zeros((draws, len(B)))
    noise = {i: np.exp(.5 * rng.standard_normal((len(storms), draws)) - .125) for i in B.issuer.unique()}
    for m, i in enumerate(storms):
        d = s.Z["hurricane_real"][ids.index(i)].astype(float)
        d = d * P.today[i] / d.sum() if i in P.index else d
        for j, b in enumerate(B.itertuples()):
            if "hurricane" in b.perils:
                loss = d.sum() if b.states == "US" else d[[s.STATES.index(q) for q in b.states.split()]].sum()
                X[:, j] = np.maximum(X[:, j], loss * noise[b.issuer][m])
    return s.lost(X, trig)


rows = []
for k, v in {"Andrew 1992": ["AL041992"], "Katrina 2005": ["AL122005"], "Ike 2008": ["AL092008"], "Sandy 2012": ["AL182012"], "Harvey and Irma 2017": ["AL092017", "AL112017"],
             "Ida 2021": ["AL092021"], "Ian 2022": ["AL092022"], "Miami 1926": ["AL071926"], "Hugo 1989": ["AL111989"]}.items():
    R = replay(v)
    rows.append({"storm": k, **{n: float((R @ w).mean()) for n, w in names.items()}})
pd.DataFrame(rows).round(4).to_csv(OUT / "past_storms.csv", index=False)
json.dump(res, open(OUT / "more_checks.json", "w"), indent=1)
print(json.dumps(res, indent=1)); print(pd.DataFrame(rows).round(3).to_string())
