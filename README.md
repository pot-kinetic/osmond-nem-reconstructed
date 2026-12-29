# Reconstruction of a weekly NEM renewable simulation, with interconnector limits

This model rebuilds David Osmond's weekly simulation of Australia's National Electricity Market (NEM) from his published method, using actual half-hourly data. It then repeats the simulation with transfer limits between the five states.

It is an independent reconstruction. It is not Osmond's code, and he has not reviewed it. Source for his method and results: [RenewEconomy, "Year 4 update", 29 January 2026](https://reneweconomy.com.au/near-100-pct-renewable-electricity-for-australias-main-grid-is-achievable-and-affordable-year-4-update/) and his 2023 and 2024 articles.

![Residual demand, published and reconstructed, and with interconnector limits](results/osmond-state-limits.png)

## Run it
Needs Python 3.12 or later (tested on 3.13, Linux). From the repository folder:

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python run_all.py
```

On Windows, use `.venv\Scripts\` in place of `.venv/bin/`. The run takes about 6 minutes on 4 processor cores and rewrites the files in `results/`.

The half-hourly input is included in `data/`, so no download is needed. To rebuild it from source, run `src/download.py`, then `src/prep.py`.

An R version, one script with the same data, method and cases, is in [`r/`](r/README.md). Its four-year figures agree with the Python version to within 0.005 percentage points or TWh/yr.

An Excel workbook with adjustable settings, single region only, is in [`excel/`](excel/README.md). It uses a dispatch rule instead of an optimisation, and gives 1.39% "other" over the four years against 1.31%.

## Method
**Osmond's published inputs**
- Wind, solar farm and rooftop solar output scaled to 60%, 20% and 25% of the previous year's demand, reset weekly.
- Storage of 24 GW / 120 GWh with 90% round-trip efficiency. Hydro between 200 and 6,000 MW.
- Weekly runs from 25 August 2021. Foresight of 24 hours (16 hours from June 2025), falling to zero over the last day of each week.

**Assumptions added here, because his dispatch rules are not published**
- Each half-hour is a linear optimisation over the visible hours. It minimises energy from "other" plant (such as gas), then its peak. Hydro runs before "other" and may refill storage.
- Storage charge carries over from week to week.
- The single-region run has no annual hydro limit. It uses 13.5 TWh/yr.
- Demand is generation less charging and pumping, plus net imports, plus rooftop solar.

**Five-region version**
- Storage is split by state demand. Hydro energy is split by state using AEMO's 2026 Integrated System Plan generation outlook for 2026-27. Each state's hydro store starts at half a year's inflow and refills at 15 TWh/yr in total, so hydro is limited by water, unlike in the single-region run. Two extra runs remove this limit.
- Two siting cases: every state's wind and solar multiplied by the same factor (Osmond's), or the same NEM wind and solar farm energy sited by state demand. Rooftop solar keeps the uniform factor.

| Link | Forward / reverse limit, MW |
|---|---|
| NSW-QLD (QNI and Terranora) | 1,000 / 1,600 |
| VIC-NSW | 1,000 / 400 |
| SA-VIC (Heywood and Murraylink) | 850 / 870 |
| NSW-SA (Project EnergyConnect), "today" cases | 350 / 350 |
| NSW-SA (Project EnergyConnect), when complete | 650 / 650 |
| TAS-VIC (Basslink) | 594 / 478 |
| VNI West, added in the "planned" cases | 1,890 / 1,670 |
| Marinus Stage 1, added in the "planned" cases | 750 / 750 |

Except for EnergyConnect's present limit, these are typical values from AEMO's 2026 Integrated System Plan inputs. EnergyConnect began at [150 MW each way](https://reneweconomy.com.au/australias-first-transmission-loop-between-three-states-set-to-fundamentally-change-flow-of-electricity/) on 1 October 2026. Its highest flow in AEMO's dispatch data was 150 MW each way in October and 350 MW each way in November and December, so "today" uses 350 MW. AEMO expects [full commissioning by the end of 2027](https://www.aemo.com.au/newsroom/news-updates/project-energyconnect-prepares-to-connect-three-nem-regions).

## Results
"Other" is demand not met by wind, solar, hydro or storage. The four-year figures cover 25 August 2021 to 26 August 2025 (209 weeks).

### Single region, against Osmond's January 2026 article
| Quantity | Osmond | Reconstruction |
|---|---|---|
| Renewable share | 98.5% | 98.7% |
| "Other" by year | 1.2, 1.1, 2.4, 1.4% | 1.0, 0.9, 2.0, 1.3% |
| Curtailment | about 16% | 15.8% |
| Hydro | about 15 TWh/yr | 13.5 TWh/yr |
| Week of 12 June 2024, "other" | 18.6% | 14.2% |
| Peak "other" | 10.2 GW | 14.7 GW (11.8 GW if each week starts half charged) |

### Single region, against his weekly posts
![Weekly residual demand, published and reconstructed](results/weekly-validation.png)

| His renewable share for the week | Weeks | Mean absolute difference, points | Mean difference (model less his) | Largest |
|---|---|---|---|---|
| 100% | 110 | 0.0 | 0.0 | 0.6 |
| 95 to 99.9% | 41 | 0.7 | +0.5 | 2.0 |
| Below 95% | 22 | 1.6 | +0.7 | 4.7 |
| All | 173 | 0.4 | +0.2 | 4.7 |

- The rule was set before the comparison: use every weekly figure of his that could be read, with the model unchanged. Of 278 weeks, 173 were found: 168 from [his Bluesky posts](https://bsky.app/profile/davidosmond.bsky.social) (August 2023 onwards) and five earlier ones from X, Mastodon, Thread Reader and RenewEconomy.
- One post repeats the previous week's label and value, so that week (starting 19 March 2025) is left out. One other post has an outdated week label, corrected from its thread.
- Of the 63 weeks below 100%, 59 agree within about 2 points. Agreement in the 110 weeks at 100% is a weaker test.
- In the four largest misses, all in May and June, the model is 3.7 to 4.7 points higher. It uses 634 to 965 GWh of hydro in those weeks, against a mean of about 260. This is a likely cause, but his weekly hydro is not published in text.
- This tests whether the reconstruction matches his model, not whether his model is realistic. Weekly peak power, hydro and curtailment were not compared.

### Five regions
| Case | "Other", % of demand, four years | Range of the four years | Latest 52 weeks |
|---|---|---|---|
| Single region | 1.3 | 0.9-2.0 | 1.5 |
| Five regions, unlimited transfer | 1.8 | 1.0-3.4 | 2.4 |
| Today's limits, Osmond's siting | 8.5 | 7.3-9.8 | 5.8 |
| EnergyConnect complete, Osmond's siting | 7.9 | 6.8-9.3 | 5.5 |
| Also VNI West and Marinus Stage 1, Osmond's siting | 5.9 | 5.2-7.5 | 3.7 |
| No transfer, Osmond's siting | 13.1 | 11.8-14.7 | 10.3 |
| Today's limits, siting by state demand | 2.4 | 1.6-4.0 | 2.8 |
| EnergyConnect complete, siting by state demand | 2.3 | 1.5-3.9 | 2.7 |
| Also VNI West and Marinus Stage 1, siting by state demand | 1.6 | 0.9-2.7 | 2.0 |

- **The result with Osmond's siting depends on the period.** Queensland had 30% of demand but 9.5% of wind output over the four years, and accounts for 66% of "other" with today's limits. Its wind share was 20% in the latest 12 months, and "other" falls from 8.5% to 5.8%.
- The latest 52 weeks run from 24 December 2025 to 22 December 2026. For all 69 weeks since 27 August 2025 the figure is 5.0%, but that period has two springs and one winter.
- There are no published Osmond results to compare with the five-region runs.

| Sensitivity, today's limits, four years | Osmond's siting | Siting by state demand |
|---|---|---|
| Main case | 8.5% | 2.4% |
| EnergyConnect at its October 2026 limit, 150 MW | 8.9% | 2.5% |
| Every link at its highest flow of 1 October to 28 December 2026 | 7.5% | 2.2% |
| No limit on hydro water | 6.2% | 1.7% |

The highest flows were 982 / 1,538 MW (NSW-QLD), 1,757 / 1,531 (VIC-NSW), 836 / 818 (SA-VIC), 350 / 350 (NSW-SA) and 597 / 478 (TAS-VIC). They did not all occur together, so this case is generous to transfer.

## 5-minute version
The simulation was repeated at 5-minute intervals for all 278 weeks and seven link cases. The share of demand met by "other" changes by 0.02 percentage points or less, and its peak is 0.3 to 0.6 GW higher. AEMO's rooftop solar estimate is half-hourly, so it was interpolated. Forecast error, reserves and frequency control are not modelled, so this does not test system security. Code, input and results are in [`five_minute/`](five_minute/README.md).

## Limitations
- Link limits are typical fixed values; actual limits vary by hour. Limits inside states, losses on links, outages, demand growth and cost are not modelled.
- Peak "other" depends on the storage carry-over rule and is the least reliable output.
- Existing pumped hydro is not modelled separately. Osmond's article describes his simulation as using the 120 GWh and existing hydro, and mentions existing pumped hydro only as counting towards that level of storage in the real system.
- With limited hydro water, the five-region runs use 10.6 to 12.2 TWh/yr of hydro, less than Osmond's 15 TWh/yr. The two runs without that limit use 13.2 and 15.6 TWh/yr.
- Recorded wind and solar output is after actual curtailment. Siting by state demand does not test whether sites exist.

## Files
| Path | Content |
|---|---|
| `src/model.py` | Optimisation window and 7-day run |
| `src/osmond.py`, `src/base.py` | Single-region inputs and runs |
| `src/regions.py` | Five-region runs |
| `src/check.py` | Checks energy balance, link limits and storage losses |
| `src/table.py`, `src/plot.py` | Summary table and chart |
| `src/validate.py`, `src/plot_validation.py` | Comparison with Osmond's weekly results |
| `src/download.py`, `src/prep.py` | Rebuild the input data |
| `r/` | R version, with its own results |
| `excel/` | Excel workbook, with its own README |
| `data/osmond_weekly_results.csv`, `data/osmond_four_week_results.csv` | Osmond's published renewable shares, with sources |
| `five_minute/` | 5-minute version, with its own README |
| `results/summary.csv` | All cases; `base_weeks.csv` and `r_*.csv` give each week |

## Licence
Code: MIT, see `LICENSE`. The NEM data in `data/nem30.parquet` and `five_minute/data/nem5.parquet` is covered by the credit below, not by the MIT licence.

## Data credit
Source data: Australian Energy Market Operator (AEMO), NEMWEB. © AEMO, used under AEMO's copyright permission. Data files: [NEM 2050 explorer](https://nemdata.gencost2050.au/developers), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes made: averaged to half-hours, short gaps interpolated, and demand recalculated as described above. Not reviewed or endorsed by AEMO. Keep this credit with any copy of the data.
