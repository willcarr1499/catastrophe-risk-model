# Catastrophe Risk and Bond Portfolio Model

**How bad can a storm year get for an insurer, and which mix of catastrophe bonds earns the most for the risk?**

Catastrophe bonds pay investors extra interest, but investors can lose their money if a major disaster hits. This project uses **Monte Carlo simulation** to model those disasters, then uses the results to build and test a $100 million bond portfolio.

## Main results

| Question | Finding |
|---|---|
| What does a 1 in 100 storm year cost Allstate? | About **$9.0 billion** after reinsurance |
| Which bond mix earns the most? | A 14 bond mix with **$5.8 million** a year in expected profit, against $3.9 million for an even split with a similar worst case |
| How did the method do on real prices? | It beat an even split in **all 7 periods** from 2021 to 2026, earning about $9.2 million a year against $6.6 million |
| Can Allstate's storm losses be estimated before earnings? | Yes, with a **40% lower** average error than a seasonal benchmark |

*Bond profits are on top of Treasury bill interest. Backtest results are before trading costs.*

### How bad can a year get?

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/storm_years_dark.svg">
  <img src="charts/storm_years_light.svg" alt="Bar chart of Allstate's simulated yearly storm losses after reinsurance. Most years fall between 3 and 7 billion dollars. The 1 in 100 year is 9.0 billion dollars.">
</picture>

The small bump near $8.4 billion is reinsurance at work: a yearly cover starts to pay there and holds many bad years at that level.

### Which mix earns the most?

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/trade_off_dark.svg">
  <img src="charts/trade_off_light.svg" alt="Chart of expected profit against worst case loss. The chosen mix earns 5.8 million dollars, an even split 3.9 million with a similar worst case, and the ten best paying bonds 6.3 million with a much larger worst case.">
</picture>

The ten best paying bonds earn a little more, but their worst case is about $66 million instead of $49 million.

### Did it work on real prices?

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/backtest_dark.svg">
  <img src="charts/backtest_light.svg" alt="Bar chart of seven backtest periods. The chosen mix earned more than an even split in all seven. The ten best paying bonds earned the most in total but lost 1.6 million dollars from April to October 2024.">
</picture>

The ten best paying bonds earned the most overall, but they lost money in the period with Hurricanes Helene and Milton. The first period, with Hurricane Ian, had only 12 bonds to choose from.

## How it works

1. **Simulate** 200,000 storm years with a Monte Carlo model. Each year randomly draws how many storms hit and how costly they are, using extreme value theory for the largest events.
2. **Estimate** each bond's expected loss from its market price, and check it against storm risk where possible.
3. **Choose** the mix with the highest expected profit at a set worst case loss (expected shortfall).
4. **Test** it on past SEC filings, stress scenarios and replays of storms such as Katrina and Ian.

The rules for each test were written before it was run. [docs/METHOD.md](docs/METHOD.md) lists them, along with everything that was added later.

## Known limits

**Storm losses**
- The 1 in 100 year estimate depends on the model. Its 90% range is $8.35 to $10.75 billion, and other versions gave $12 to $23 billion.
- One step was added after an earlier version missed a published risk figure: Allstate's share of a storm shrinks as storms get bigger. Without it, the estimate is $13.9 billion.

**Bond portfolio**
- Expected losses and payout triggers are estimates, because full bond terms are private.
- Expected losses taken from prices were about 1.8 times the storm based figures for seven Florida bonds. That missed the limit of 1.5 set in advance.
- The chosen mix has more bad years: a 10% chance of losing over $20 million, against 4%.
- It passed 11 of 12 stress tests. It failed when insurers fare very differently in the same storm.

**Backtest**
- Most of the backtest lead came from higher interest in a fairly calm period.
- The period with Hurricane Ian is the weakest, with only 12 bonds. Under looser rules on which bonds count, the even split wins that period.

**Earnings preview**
- Most of the gain comes from Allstate's own monthly announcements, which cover two of the three months. The extra gain from storm data could be luck.

## What is in here

| Folder | What it does |
|---|---|
| `storm_model` | Allstate's losses in 200,000 simulated years, before and after reinsurance |
| `storm_tracks` | Replays 390 real storm tracks since 1900 over today's homes |
| `expected_loss` | Estimates the expected loss of 198 US catastrophe bonds from their prices |
| `bond_portfolio` | Chooses the mix and stress tests it |
| `backtest` | Repeats the choice at seven past dates and scores it on real prices |
| `earnings_preview` | Estimates Allstate's quarterly storm losses before earnings |
| `charts` | Draws the charts on this page from the saved results |
| `tests` | Automatic checks, including that this page matches the saved results |

## Run it

Built and tested with Python 3.13, NumPy 2.5, pandas 3.0, SciPy 1.18 and Matplotlib 3.11.

```
pip install -r requirements.txt
python run_all.py
python -m pytest tests
```

`run_all.py` rebuilds every result from the data in this repository, which takes about five minutes on four processor cores. No downloads or accounts are needed. Small differences are possible with other versions of the libraries.

**Data:** SEC filings, NOAA, the National Hurricane Center, Allstate reports and other public sources. Full list and credits in [docs/SOURCES.md](docs/SOURCES.md).

**Methods:** Monte Carlo simulation, extreme value theory, Value at Risk, expected shortfall, portfolio optimization, stress testing, backtesting

**Tools:** Python, NumPy, pandas, SciPy, Matplotlib

*Research project, not investment advice. Not affiliated with Allstate or any bond issuer.*
