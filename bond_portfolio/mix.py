"""Choosing how much of each bond to hold: most expected profit for a set average loss in the worst 1% of years."""
import numpy as np
from scipy.optimize import linprog

TOTAL, STEP, ONE, ISSUER = 100., .25, .10, .20


def tail(L, w, level=.99):
    p = L @ w
    n = int(round(len(p) * (1 - level)))
    worst = np.argpartition(p, -n)[-n:]
    return float(p[worst].mean()), worst


def groups(bonds):
    return np.array([(bonds.issuer == n).values.astype(float) for n in bonds.issuer.unique()])


def best(L, profit, cap, bonds, tol=2e-3, tries=1500, cap5=None):
    """Linear program with cuts: each round adds the worst years of the current mix as a new limit, until none is broken.
    `cap5` adds a limit on the average loss in the worst 5% of years."""
    A = list(groups(bonds))
    b = [ISSUER] * len(A)
    for _ in range(tries):
        r = linprog(-profit, A_ub=np.array(A), b_ub=np.array(b), A_eq=np.ones((1, len(profit))), b_eq=[1], bounds=[(0, ONE)] * len(profit), method="highs")
        if r.status != 0:
            return None
        fine = True
        for level, limit in ((.99, cap), (.95, cap5)):
            if limit is None:
                continue
            loss, years = tail(L, r.x, level)
            if loss > limit * (1 + tol):
                fine = False
                A.append(L[years].mean(0))
                b.append(limit)
        if fine:
            return r.x
    raise RuntimeError("the mix did not settle")


def rounded(w, bonds):
    """Whole steps of $250,000 that add up to the total and respect every limit."""
    G = groups(bonds)
    x = np.floor(w * TOTAL / STEP + 1e-9) * STEP
    for j in np.argsort(-(w * TOTAL - x)):
        if x.sum() >= TOTAL - 1e-9:
            break
        y = x.copy()
        y[j] += STEP
        if w[j] > 0 and y[j] <= ONE * TOTAL + 1e-9 and (G @ y <= ISSUER * TOTAL + 1e-9).all():
            x = y
    assert abs(x.sum() - TOTAL) < 1e-6, x.sum()
    return x / TOTAL
