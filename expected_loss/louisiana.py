"""Storm based expected loss for three Louisiana Citizens bonds, as a check on the price based estimate. See docs/METHOD.md."""
import itertools
from pathlib import Path
import numpy as np
import pandas as pd

H = Path(__file__).resolve().parent
P = pd.read_csv(H / "results/expected_loss_from_pay.csv").set_index("bond")
# Florida Hurricane Catastrophe Fund industry curve: loss ($ billion) and return period (years)
L, T = np.array([10.59, 21.76, 31.36, 38.32, 72.93, 109.83]), np.array([8.88, 17.13, 26.33, 34.61, 100, 250])
FIRST, SECOND = (1950, 122), (2000, 96)  # published top of the 2025 and 2024 programs ($ million) and their return periods


def straight(slope):
    return lambda x, top, years: (x / top) ** -slope / years


def fund(x, top, years):
    at = np.exp(np.interp(np.log(years), np.log(T), np.log(L)))
    return np.exp(-np.interp(np.log(x / top * at), np.log(L), np.log(T)))


def layer(f, start, size, top, years, scale=1.):
    return 100 * f(np.linspace(start, start + size, 201) / scale, top, years).mean()


rows = []
for bond, start, size in (("Bayou Re 2024-1 A", 1330, 670), ("Bayou Re 2024-1 B", 500, 300), ("Bayou Re 2025-1 A", 1050, 280)):
    mid = np.exp(np.mean(np.log([layer(f, start, size, *FIRST) for f in (straight(1.4), fund)])))
    every = [layer(f, start, size, t, y, s) for f, (t, y), s in itertools.product((straight(1.25), straight(1.55), fund), (FIRST, SECOND), (.8, 1, 1.25))]
    rows.append((bond, start, size, mid, min(every), max(every)))
out = pd.DataFrame(rows, columns=["bond", "start", "size", "storm", "storm_low", "storm_high"]).set_index("bond").join(P[["market_spread", "expected_loss_pct", "low", "high"]])
out.round(2).to_csv(H / "results/louisiana_citizens.csv")
print(out.round(2).to_string())
print("typical gap x", round(float(np.exp(np.abs(np.log(out.expected_loss_pct / out.storm)).mean())), 2))
