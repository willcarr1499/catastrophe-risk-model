# Method, rules and checks

The rules for each part were written before that part was run. This page is a shorter version, edited for publication. Steps added after seeing results are marked **Added later**, because they deserve less weight.

Published risk figures from Allstate and Florida Citizens had been seen before these rules were written. So had an earlier bond portfolio built on data that cannot be shared. The tests are therefore not fully blind.

## 1. Storm losses (`storm_model`)

**Money** is in millions of 2026 dollars. Old storm costs are raised for inflation plus 1.5% a year for growth in homes.

**Each simulated year**
- Draws how many hurricanes, severe storms, winter storms and wildfires cause at least $1 billion of damage (negative binomial or Poisson).
- Draws the cost of each from a generalized Pareto distribution, the standard extreme value model for the amount above a high level.
- Takes Allstate's part of the bill. For hurricanes and fires this comes from Allstate's published losses. For other storms it comes from its market share in the states hit.
- Adds smaller storms, then applies the April 2026 reinsurance program: Allstate keeps the first $1 billion of an event, and 95% of the next $10.5 billion is covered, up to twice a year. Two yearly covers sit on top.

**Changes tested against the first version**

| Change | Test | Result |
|---|---|---|
| Rising number of severe storms | Forecast 2015 to 2025 from earlier years only | Kept: average miss 2.3 storms a year against 3.4 |
| 17 published hurricane losses instead of 8, Florida apart | Each storm predicted with that storm left out | Kept |
| Hurricane damage from real tracks over county home values | Same test | Failed, not used. Shown as a second opinion: $23 billion |
| Allstate's share shrinks as storms get bigger | Same test | Kept, error 0.70 against 0.78. **Added later**, after a version of the model missed a published risk figure for an Allstate bond. Without it: $13.9 billion |

**Uncertainty:** the history is resampled and the model refitted 500 times. That gives the 90% range. It does not cover the choice of model, which matters more.

## 2. Storms by state (`storm_tracks`)

- Every tropical storm or hurricane that reached a US county from 1900 to 2025, replayed 100 times with a small random shift in path and wind.
- Wind falls with distance from the centre (Willoughby formula). Damage follows Emanuel's curve.
- Damage is scaled to insured dollars by region, using recorded storm costs since 1980.
- Severe storms, winter storms and wildfires are split across states using past events of the same kind.

## 3. Expected loss of each bond (`expected_loss`)

Full bond terms are private, so expected loss is estimated from what each bond pays.
- The shape comes from a published study of 249 bonds (Mevorach, 2018). The level comes from a catastrophe bond fund's report for March 2026.
- Left out: flood bonds, margins of 2.5% or less, and prices below 0.90.

**Checks**

| Check | Result |
|---|---|
| Four Mexico bonds with published expected loss | Passed. All inside the 80% range, typical miss 1.14 times |
| Seven Florida Citizens bonds against a storm based estimate | **Failed.** Typical gap 1.77 times, limit 1.5 |
| Three Louisiana Citizens bonds against a storm based estimate (**added later**) | Typical gap 1.43 times |

The estimate comes from the price, so it cannot show that a bond is cheap. What the portfolio adds is spreading out bonds that do not lose together.

## 4. Choosing the mix (`bond_portfolio`)

**Bonds:** 52 US bonds priced in an SEC filing on April 30, 2026, maturing at least a year later, each with a confirmed area. Bonds sold as "multistate" or "regional" are left out because the states are not named.

**Shared storms:** every bond meets the same simulated years, so bonds that fail together show up.
- Earthquakes: $960 million of insured losses a year, assumed.
- Each issuer gets its own random factor per event, with a spread of 0.5 in logs, assumed.
- Triggers are assumed. The chance of any loss is set at 1.25 times the expected loss.

**The choice:** the most expected profit with the average loss in the worst 1% of years no higher than an even split. At most 10% in one bond and 20% with one issuer. 100,000 years choose the mix and 200,000 fresh years score it.

**Holds up means** more profit than an even split and a worst case at most 10% larger.
- Passed 11 of 12 named tests and 98% of 300 random draws of the error in expected loss.
- Failed when insurers fare very differently in the same storm: worst case $45 million against $38 million.
- In nine replayed storm cases, the chosen mix loses more than the even split in seven.

**Added later:** a steadier mix that also limits the worst 5% of years. It earns $5.4 million, with an 8% chance of losing over $20 million.

## 5. Backtest (`backtest`)

**Question:** if the mix had been chosen at each past date with what was known then, would it have earned more than an even split?
- Eight filing dates from October 2021 to April 2026 give seven periods that do not overlap. No readable filing was found for 2022, so the first period lasts 18 months.
- Expected loss uses only the 2018 study. Hurricanes use only tracks up to each date.
- Not rewound: storm dollar sizes use data to 2025, and some area labels come from later filings.
- Return is the margin plus the price change. Treasury bill interest and trading costs are left out.
- A bond missing at the end counts as sold at its starting price.
- Prices come from Stone Ridge funds. Fourteen wind bonds for October 2024 use a Pioneer fund's prices.

**Pass rule set in advance:** more in total and in more than half of the periods.

| Period | Bonds | Even split | Chosen mix | Ten best paying |
|---|---|---|---|---|
| Oct 2021 to Apr 2023 | 12 | $3.5M | $3.9M | $3.7M |
| Apr 2023 to Oct 2023 | 34 | $6.2M | $8.1M | $9.6M |
| Oct 2023 to Apr 2024 | 44 | $4.2M | $5.8M | $5.7M |
| Apr 2024 to Oct 2024 | 68 | $4.6M | $4.9M | loss of $1.6M |
| Oct 2024 to Apr 2025 | 80 | $3.1M | $5.1M | $6.0M |
| Apr 2025 to Oct 2025 | 102 | $6.5M | $10.5M | $16.0M |
| Oct 2025 to Apr 2026 | 100 | $1.5M | $3.1M | $3.6M |
| **Total** | | **$29.6M** | **$41.5M** | **$43.1M** |

**Added later**
- About $11 million of the $12 million lead is higher interest, so it is mostly pay for taking risk in years without a giant loss.
- Allowing bonds due to mature inside a period, the even split wins the Ian period, $1.1 million to $0.9 million. Also allowing bonds without a confirmed area, it wins $1.6 million against a loss of $1.2 million. The chosen mix still leads in total both ways.

## 6. Earnings preview (`earnings_preview`)

Allstate announces most months' catastrophe losses about three weeks after they end, so two of three months are known before the quarter closes. The last month is the usual loss for the season plus how unusual that month's storms were. Every quarter is estimated from earlier ones only.

| 31 quarters from 2019 | Average miss | Per share |
|---|---|---|
| Usual loss for the season | $338 million | $0.97 |
| Announced months plus a usual third month | $216 million | $0.62 |
| Preview | $204 million | $0.58 |

- Against the seasonal benchmark, the odds of luck are 0.6%. Against the announced months alone they are 26%, so the storm data's extra gain is not proven.
- 19 of 31 quarters were within 25% of the reported loss.
- Other versions were tried on the same quarters. None did clearly better.
- The storm inputs are already added up by quarter in the data file. The storm tracker that made them is not in this repository.
