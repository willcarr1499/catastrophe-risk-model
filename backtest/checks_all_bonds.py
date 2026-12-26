"""Added after the first results: what if bonds without a named area had been allowed?
Multiple peril bonds are treated as national, wind bonds without a named state as any US hurricane. Also allows bonds due during the period."""
import numpy as np
import pandas as pd
import backtest as b
import checks as c
from backtest import x, s

plain = b.area


def anywhere(bond, hazard):
    return plain(bond, hazard) or (None if hazard == "E" else ("National", "US", "hurricane severe winter wildfire quake") if hazard == "M" else ("US wind", "US", "hurricane"))


if __name__ == "__main__":
    b.area = anywhere
    rows = []
    for i, (day, end) in enumerate(zip(b.DATES[:-1], b.DATES[1:])):
        k, earned = c.wider(day, end)
        b.as_of(day)
        pay, el, n = k.pay.values / 100, k.expected_loss.values / 100, len(k)
        L, _, _ = s.world(k, el, 100_000, 90 + i)
        e = np.full(n, 1 / n)
        w = x.rounded(x.best(L, pay - el, x.tail(L, e)[0], k), k)
        top = np.argsort(-(pay - el))[:10]
        gone = ~k.bond.isin(b.prices(end).index) & (k.maturity > pd.Timestamp(end))
        rows.append({"start": day, "end": end, "bonds": n, "chosen": w @ earned, "equal": earned.mean(), "ten_best": earned[top].mean(), "missing_chosen": w[gone].sum(), "missing": int(gone.sum()),
                     "worst_held": "; ".join(f"{k.bond[j]} {w[j]:.1%} {earned[j]:.0%}" for j in np.argsort(w * earned)[:4] if w[j] * earned[j] < 0)})
    r = pd.DataFrame(rows).round(4)
    r.to_csv(b.HERE / "results/all_bonds.csv", index=False)
    print(r.to_string()); print(r[["chosen", "equal", "ten_best"]].sum())
