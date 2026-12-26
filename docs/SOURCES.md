# Sources and credits

Links for single figures are in the data files themselves, in the `source` columns.

| Used for | Source |
|---|---|
| Bond prices, margins and maturities | SEC filings of Stone Ridge funds and Pioneer funds. Links in `backtest/data/SOURCES.csv` |
| Bond areas | SEC filings of Pioneer funds, Florida Citizens and Louisiana Citizens |
| Storm costs, 1980 to 2024 | NOAA National Centers for Environmental Information, [Billion Dollar Weather and Climate Disasters](https://www.ncei.noaa.gov/access/billions/) |
| Storm costs, 2025 on | **Climate Central**, [Billion Dollar Disasters](https://www.climatecentral.org/climate-services/billion-dollar-disasters) |
| Storm tracks | National Hurricane Center, HURDAT2 |
| Homes and home values by county | US Census Bureau, 2010 |
| Insured losses of nine past hurricanes | Insurance Information Institute |
| Allstate losses, premiums and shares | Allstate filings and news releases, plus Insurance Journal, Reinsurance News, AM Best and other press reports |
| Shape of the expected loss formula | Mevorach (2018), University of Rochester, [Catastrophe Bond Pricing](https://www.sas.rochester.edu/eco/undergraduate/papers/mevorach---catastrophe-bond-pricing,-2018.pdf) |
| Level of the expected loss formula | HANetf, [catastrophe bond report, April 2026](https://hanetf.com/monthly-reports/cat-bond-quarterly-report-april-2026/) |
| Check on four Mexico bonds | World Bank case study, 2024 |
| Check on Florida bonds | Florida Citizens loss report (February 2025) and risk transfer update (June 2025), Florida Hurricane Catastrophe Fund bonding capacity report (May 2026) |
| Check on Louisiana bonds | Louisiana Citizens audit, 2025 |

**Reuse:** Climate Central allows non commercial use of its figures with credit and a link. They are part of `storm_model/data/catalog.csv` and `storm_tracks/data/billion_dollar_events_by_state.csv`. The other sources keep their own terms.

**Changes made:** storm costs were restated in 2026 dollars, sorted by type and split by state.

**Good to know**
- Some storm losses are first estimates. A few releases do not say whether the figure is before or after reinsurance, including Hurricane Michael ($136 million) and Hurricane Helene ($630 million).
- Bond prices were copied from the filings, then compared with them a second time. The totals match the subtotals printed in the filings wherever the full list could be read.
