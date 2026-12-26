"""Extra checks added AFTER the first results were seen. They change nothing in backtest.py."""
import json
import numpy as np
import pandas as pd
import backtest as b
from backtest import x, s

rng = np.random.default_rng(5)


def wider(day, end):
    """Also allows bonds due to mature during the period. Ones gone by the end are taken as repaid in full on their due date."""
    t = b.prices(day)
    start, stop = pd.Timestamp(day), pd.Timestamp(end)
    t["pay"] = t.margin - (t.price - 1) * 100 / ((t.maturity - start).dt.days / 365.25)
    t["a"] = [b.area(n, h) for n, h in zip(t.index, t.hazard)]
    k = t[(t.price >= .9) & (t.margin > 2.5) & (t.maturity >= start + pd.Timedelta(days=90)) & t.a.notna() & (t.pay > .5)].copy()
    k["area"], k["states"], k["perils"] = zip(*k.a)
    k["issuer"], k["expected_loss"] = [b.issuer(n) for n in k.index], 1.37 * (k.pay / 6.35) ** 1.21
    k = k.drop(columns="a").reset_index()
    last = k.bond.map(b.prices(end).price)
    due = last.isna() & (k.maturity <= stop)
    held = (np.minimum(k.maturity, stop).where(due, stop) - start).dt.days / 365.25
    return k, ((k.margin / 100 * held + last.where(~due, 1.).fillna(k.price) - k.price) / k.price).values


def main():
    rows = []
    held = pd.read_csv(b.HERE / "results/bonds.csv")
    for i, (day, end) in enumerate(zip(b.DATES[:-1], b.DATES[1:])):
        h = held[held.start == day]
        k, got = wider(day, end)
        b.as_of(day)
        row = {"start": day}
        for name, (t, earned) in {"as_built": (b.usable(day, end), h.earned.values), "wider": (k, got)}.items():
            pay, el, n = t.pay.values / 100, t.expected_loss.values / 100, len(t)
            for seed in (range(4) if name == "as_built" else [0]):
                L, _, _ = s.world(t, el, 100_000, 50 + 10 * seed + i)
                e = np.full(n, 1 / n)
                w = x.rounded(x.best(L, pay - el, x.tail(L, e)[0], t), t)
                row |= {f"{name}_{seed}": w @ earned}
            row |= {name + "_equal": earned.mean(), name + "_bonds": n}
            if name == "wider":
                order = np.argsort(-w)
                row["wider_worst"] = "; ".join(f"{t.bond[j]} {w[j]:.0%} {earned[j]:.0%}" for j in order if w[j] > 0 and earned[j] < 0)
                top = np.argsort(-(pay - el))[:10]
                row["wider_ten"] = earned[top].mean()
        # random mixes with as many bonds as the chosen one
        m = int((h.chosen > 0).sum())
        draws = np.array([h.earned.values[rng.choice(len(h), m, replace=False)].mean() for _ in range(5000)])
        row |= {"held": m, "beats_random": (h.chosen @ h.earned > draws).mean(), "chosen_pay": h.chosen @ h.pay, "equal_pay": h.pay.mean()}
        row["share_from_pay"] = ((h.chosen - h.equal) @ (h.margin / h.price)) / 100 * (pd.Timestamp(end) - pd.Timestamp(day)).days / 365.25
        d = (h.chosen - h.equal) * h.earned
        row["biggest"] = "; ".join(f"{h.bond[j]} {h.chosen[j]:.0%} earned {h.earned[j]:.0%}" for j in (h.chosen * h.earned).abs().nlargest(4).index)
        row["worst_held"] = "; ".join(f"{h.bond[j]} {h.chosen[j]:.1%} {h.earned[j]:.0%}" for j in h[h.chosen > 0].earned.nsmallest(3).index)
        row["worst_any"] = "; ".join(f"{h.bond[j]} {h.earned[j]:.0%}" for j in h.earned.nsmallest(4).index)
        rows.append(row)
    r = pd.DataFrame(rows)
    r.round(4).to_csv(b.HERE / "results/checks.csv", index=False)
    for _, q in r.round(4).iterrows():
        print(q.to_dict(), "\n")
    print({c: round(float(r[c].sum()), 4) for c in r.columns if c.startswith(("as_built_", "wider_")) and "bonds" not in c and "worst" not in c}, r.share_from_pay.sum())


if __name__ == "__main__":
    main()
