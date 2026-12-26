"""Draw the charts on the front page from the saved results, once for light screens and once for dark ones."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
LOOKS = {
    "light": {"back": "#ffffff", "ink": "#191919", "quiet": "#59636e", "grid": "#e3e6ea", "chosen": "#257de0", "even": "#f47230", "ten": "#00b894"},
    "dark": {"back": "#0d1117", "ink": "#efefef", "quiet": "#9aa4af", "grid": "#262c36", "chosen": "#338ced", "even": "#e76624", "ten": "#00a888"},
}
plt.rcParams.update({"font.family": "sans-serif", "font.size": 12, "svg.fonttype": "path", "svg.hashsalt": "charts"})


def canvas(c, title, note, height=4.7):
    fig, ax = plt.subplots(figsize=(9, height), facecolor=c["back"])
    ax.set_facecolor(c["back"])
    fig.subplots_adjust(left=.085, right=.97, top=.80, bottom=.14)
    fig.text(.02, .945, title, color=c["ink"], fontsize=15, fontweight="bold", va="center")
    fig.text(.02, .88, note, color=c["quiet"], fontsize=11.5, va="center")
    for side in ax.spines.values():
        side.set_visible(False)
    ax.tick_params(length=0, pad=7, colors=c["quiet"], labelsize=11)
    ax.set_axisbelow(True)
    return fig, ax


def save(fig, name, look):
    fig.savefig(HERE / f"{name}_{look}.svg", facecolor=fig.get_facecolor(), metadata={"Date": None})
    plt.close(fig)


def storm_years(look, c):
    t = pd.read_csv(ROOT / "storm_model/results/loss_histogram.csv")
    level = pd.read_csv(ROOT / "storm_model/results/compare.csv", index_col=0).loc["var_0.99", "final model"] / 1000
    share = t.years / t.years.sum() * 100
    fig, ax = canvas(c, "Most years are costly, a few are severe", "Allstate's storm losses after reinsurance in 200,000 simulated years, share of years")
    left, edge = t["from"] / 1000, 14
    show = left < edge
    ax.bar(left[show] + .25, share[show], width=.44, color=c["chosen"])
    ax.axvline(level, ymax=.93, color=c["quiet"], lw=1.5, dashes=(6, 4))
    ax.text(level + .2, share.max() * .93, f"1 in 100 year: ${level:.1f} billion", color=c["ink"], fontweight="bold", va="center")
    ax.text(level + .2, share.max() * .84, "Only 1% of years cost more", color=c["quiet"], va="center")
    ax.grid(axis="y", color=c["grid"], lw=1)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.set_xlim(0, edge)
    ax.set_xticks(range(0, edge + 1, 2), [f"${v}B" for v in range(0, edge + 1, 2)])
    ax.set_xlabel(f"Loss in the year, 2026 dollars. {share[~show].sum():.1f}% of years are above ${edge} billion and not drawn.", color=c["quiet"], labelpad=8)
    save(fig, "storm_years", look)


def backtest(look, c):
    p = pd.read_csv(ROOT / "backtest/results/periods.csv")
    ways = [("chosen", "Chosen mix", "chosen"), ("equal", "Even split", "even"), ("ten_best", "Ten best paying bonds", "ten")]
    fig, ax = canvas(c, "The chosen mix beat an even split in every period", "Earned on $100 million above Treasury bills, before trading costs", 5)
    fig.subplots_adjust(top=.76, bottom=.17)
    at, wide = np.arange(len(p)), .25
    for k, (col, name, color) in enumerate(ways):
        ax.bar(at + (k - 1) * (wide + .02), p[col] * 100, width=wide, color=c[color], label=f"{name}: ${p[col].sum() * 100:.1f}M in total")
    low = p.ten_best.idxmin()
    ax.text(low + wide + .02, p.ten_best[low] * 100 - .3, f"lost ${-p.ten_best[low] * 100:.1f}M", color=c["ink"], ha="center", va="top", fontsize=10.5)
    ax.axhline(0, color=c["quiet"], lw=1)
    ax.grid(axis="y", color=c["grid"], lw=1)
    ax.set_ylim(-3, 17)
    ax.set_yticks(range(0, 17, 4), [f"${v}M" for v in range(0, 17, 4)])
    month = lambda d: pd.Timestamp(d).strftime("%b %Y")
    names = [f"{month(a)}\nto {month(b)}\n{n} bonds" for a, b, n in zip(p.start, p.end, p.bonds)]
    ax.set_xticks(at, names, fontsize=10)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(.012, .855), ncols=3, frameon=False, labelcolor=c["ink"], fontsize=11, handlelength=1, handleheight=1, columnspacing=1.8)
    save(fig, "backtest", look)


def trade_off(look, c):
    r = pd.read_csv(ROOT / "bond_portfolio/results/curve.csv")
    m = json.loads((ROOT / "bond_portfolio/results/portfolio.json").read_text())["mixes"]
    fig, ax = canvas(c, "More expected profit for a similar worst case", "Expected yearly profit on $100 million, by average loss in the worst 1% of years")
    r = r[r.worst_1pct >= .28]
    ax.plot(r.worst_1pct * 100, r.profit * 100, color=c["quiet"], lw=2, solid_capstyle="round")
    ax.text(37.5, 4.72, "Best mix the model finds\nat each worst case", color=c["quiet"], ha="left", va="center", linespacing=1.3)
    for key, name, color, dx, dy, side in [("chosen", "Chosen mix", "chosen", -.8, .32, "right"), ("equal", "Even split", "even", 1.1, 0, "left"), ("ten best paying", "Ten best paying bonds", "ten", 3.5, -.4, "right")]:
        x, y = m[key]["worst_1pct"] * 100, m[key]["profit"] * 100
        ax.plot(x, y, "o", ms=12, color=c[color], mec=c["back"], mew=2, zorder=3)
        ax.text(x + dx, y + dy, f"{name}: ${y:.1f}M", color=c["ink"], ha=side, va="center", fontweight="bold" if key == "chosen" else "normal")
    ax.grid(axis="y", color=c["grid"], lw=1)
    ax.set_xlim(27, 72)
    ax.set_ylim(3, 7)
    ax.set_yticks(range(3, 8), [f"${v}M" for v in range(3, 8)])
    ax.set_xticks(range(30, 71, 10), [f"${v}M" for v in range(30, 71, 10)])
    ax.set_xlabel("Average loss in the worst 1% of simulated years. The profit axis starts at $3M.", color=c["quiet"], labelpad=8)
    save(fig, "trade_off", look)


if __name__ == "__main__":
    for look, colors in LOOKS.items():
        storm_years(look, colors)
        backtest(look, colors)
        trade_off(look, colors)
    print("Six charts saved")
