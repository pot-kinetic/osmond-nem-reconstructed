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

On Windows, use `.venv\Scripts\` in place of `.venv/bin/`. The run takes about 5 minutes on 4 processor cores and rewrites the files in `results/`.

The half-hourly input is included in `data/`, so no download is needed. To rebuild it from source, run `src/download.py`, then `src/prep.py`.

## Method
**Osmond's published inputs**
- Wind, solar farm and rooftop solar output scaled to 60%, 20% and 25% of the previous year's demand, reset weekly.
- Storage of 24 GW / 120 GWh with 90% round-trip efficiency. Hydro between 200 and 6,000 MW.
- Weekly runs from 25 August 2021. Foresight of 24 hours (16 hours from June 2025), falling to zero over the last day of each week.

**Assumptions added here, because his dispatch rules are not published**
- Each half-hour is a linear optimisation over the visible hours. It minimises energy from "other" plant (such as gas), then its peak. Hydro runs before "other" and may refill storage.
- Storage charge carries over from week to week.
- Demand is generation less charging and pumping, plus net imports, plus rooftop solar.

**Five-region version**
- Storage is split by state demand. Hydro energy is split by state using AEMO's 2026 Integrated System Plan generation outlook for 2026-27. Each state's hydro store starts at half a year's inflow and refills at 15 TWh/yr in total.
- Two siting cases: every state's wind and solar multiplied by the same factor (Osmond's), or the same NEM wind and solar farm energy sited by state demand. Rooftop solar keeps the uniform factor.

| Link | Forward / reverse limit, MW |
|---|---|
| NSW-QLD | 1,000 / 1,600 |
| VIC-NSW | 1,000 / 400 |
| SA-VIC | 850 / 870 |
| NSW-SA (Project EnergyConnect, full rating) | 650 / 650 |
| TAS-VIC | 594 / 478 |
| VNI West, added in the "planned" cases | 1,890 / 1,670 |
| Marinus Stage 1, added in the "planned" cases | 750 / 750 |

## Results, 25 August 2021 to 26 August 2025 (209 weeks)
| Quantity | Osmond | Reconstruction |
|---|---|---|
| Renewable share | 98.5% | 98.7% |
| "Other" by year | 1.2, 1.1, 2.4, 1.4% | 1.0, 0.9, 2.0, 1.3% |
| Curtailment | about 16% | 15.8% |
| Hydro | about 15 TWh/yr | 13.5 TWh/yr |
| Week of 12 June 2024, "other" | 18.6% | 14.2% |
| Peak "other" | 10.2 GW | 14.8 GW (11.8 GW if each week starts half charged) |

| Case | "Other", % of demand | Range of the four years |
|---|---|---|
| Single region | 1.3 | 0.9-2.0 |
| Five regions, unlimited transfer | 1.8 | 1.1-3.4 |
| Today's limits, Osmond's siting | 7.9 | 6.8-9.3 |
| Plus VNI West and Marinus Stage 1, Osmond's siting | 5.9 | 5.2-7.5 |
| No transfer, Osmond's siting | 13.1 | 11.8-14.7 |
| Today's limits, siting by state demand | 2.3 | 1.5-3.9 |
| Plus VNI West and Marinus Stage 1, siting by state demand | 1.6 | 0.9-2.7 |

With no limit on hydro water, "today's limits" gives 6.0% (Osmond's siting) and 1.7% (siting by state demand).

## Limitations
- Link limits are typical fixed values; actual limits vary by hour. Limits inside states, losses on links, outages, demand growth and cost are not modelled.
- Peak "other" depends on the storage carry-over rule and is the least reliable output.
- Osmond counts existing pumped hydro in addition to the 120 GWh. It is not modelled separately here.
- The five-region runs use less hydro (10.7 to 12.2 TWh/yr) than Osmond's 15 TWh/yr.
- Recorded wind and solar output is after actual curtailment. Siting by state demand does not test whether sites exist.

## Files
| Path | Content |
|---|---|
| `src/model.py` | Optimisation window and 7-day run |
| `src/osmond.py`, `src/base.py` | Single-region inputs and runs |
| `src/regions.py` | Five-region runs |
| `src/check.py` | Checks energy balance, link limits and storage losses |
| `src/table.py`, `src/plot.py` | Summary table and chart |
| `src/download.py`, `src/prep.py` | Rebuild the input data |
| `results/summary.csv` | All cases; `base_weeks.csv` and `r_*.csv` give each week |

## Licence
Code: MIT, see `LICENSE`. The data in `data/` is covered by the credit below, not by the MIT licence.

## Data credit
Source data: Australian Energy Market Operator (AEMO), NEMWEB. © AEMO, used under AEMO's copyright permission. Data files: [NEM 2050 explorer](https://nemdata.gencost2050.au/developers), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes made: averaged to half-hours, short gaps interpolated, and demand recalculated as described above. Not reviewed or endorsed by AEMO. Keep this credit with any copy of the data.
