# 5-minute version

The main model in this repository uses half-hourly data. This folder repeats the simulation at 5-minute intervals, to test whether the interval length affects the results.

![Residual generation at 5-minute and 30-minute resolution](results/five-minute-comparison.png)

## Result

Changing from 30-minute to 5-minute intervals changes the share of demand met by other generation by 0.02 percentage points or less in all seven cases. All 278 weeks (25 August 2021 to 22 December 2026) were run at 5 minutes, with no sampling of weeks.

| Case | Other, 5 min (%) | Other, 30 min (%) | Peak other, 5 min (GW) | Peak other, 30 min (GW) | Largest weekly difference (points) |
|---|---|---|---|---|---|
| Single region | 1.31 | 1.31 | 15.0 | 14.7 | 0.02 |
| Unlimited links | 1.82 | 1.82 | 15.3 | 14.7 | 0.69 |
| Today's links, Osmond's uniform siting | 8.47 | 8.46 | 15.4 | 15.1 | 0.37 |
| Today's links, farms sited by state demand | 2.41 | 2.40 | 14.4 | 14.1 | 0.18 |
| Planned links, uniform siting | 5.95 | 5.94 | 15.0 | 14.7 | 0.29 |
| Planned links, sited by state demand | 1.60 | 1.59 | 14.2 | 13.8 | 0.33 |
| No links | 13.11 | 13.10 | 16.0 | 15.7 | 0.31 |

"Other" is the share over the 209 weeks to 26 August 2025. Peaks and weekly differences cover all 278 weeks. For the latest 52 weeks the two resolutions agree within 0.01 points in every case. Curtailment changes by 0.01 points or less. Peak other generation is 0.3 to 0.6 GW higher at 5 minutes.

Weekly differences in the linked cases are of both signs and average 0.02 points or less in absolute value.

## Why the difference is small

- Energy is identical by construction: each half hour of 5-minute data has the same mean as the 30-minute input.
- Storage has 24 GW of power and 120 GWh of energy. The mean departure of 5-minute residual demand from its half-hour mean is 0.45 GW, and 99.9% of departures are below 3.6 GW.
- Foresight is perfect, so the model positions storage before each change.

Residual demand (demand less scaled wind and solar) has a mean 5-minute change of 0.37 GW; 99.9% of changes are below 2.4 GW. The largest is 9.5 GW, on 10 August 2022 between 11:35 and 11:40. It comes from recorded falls in wind and solar farm output in the same interval, multiplied by about five. The simultaneous fall suggests curtailment rather than weather; this was not checked.

## Method

- Model, cost order, storage, links, hydro water, weekly scale factors and foresight (24 h; 16 h from 1 June 2025) are those of the 30-minute runs. Every step in the look-ahead is 5 minutes, and the dispatch is solved again every 5 minutes (560,448 solves per case).
- Link limits (MW, forward/reverse). Today: NSW-QLD 1000/1600, VIC-NSW 1000/400, SA-VIC 850/870, NSW-SA 350/350, TAS-VIC 594/478. Planned: NSW-SA 650/650, plus VNI West 1890/1670 and Marinus Link Stage 1 750/750.
- Wind, solar farm, hydro and demand: 5-minute AEMO data from nemdata.gencost2050.au.
- Rooftop solar: AEMO's estimate is half-hourly. It was interpolated linearly between half-hour midpoints with half-hour means preserved.
- Demand: AEMO's 5-minute regional demand gives the shape inside each half hour; the half-hour mean is the one used in the 30-minute runs.

## Sensitivity to the inputs

| Input change | Case | Other (%) |
|---|---|---|
| Rooftop given the same relative 5-minute variation as the state's solar farms | Single region | 1.31 |
| Same | Today's links, uniform siting | 8.47 |
| Demand built from 5-minute metered generation and flows | Single region | 1.31 |

## Checks

- 30-minute runs repeated with this code agree with the main results in `../results/` within 0.002 points.
- 5-minute dispatch, all seven cases: power balance error 0.002 MW or less, store balance error 0.008 MWh or less, no flow above its limit, no simultaneous charging and discharging.

## Limitations

- Not modelled: forecast error, reserves, frequency control, ramp limits of thermal and hydro plant, and limits within states. The result shows that interval length has little effect on the energy balance. It does not show that the system would be secure at 5-minute or shorter times.
- Multiplying today's wind and solar by three to five also multiplies their short-term variation. A larger, more dispersed fleet would vary less, so the 5-minute changes above are probably overstated.
- Peak other generation is low confidence, as in the 30-minute runs, because Osmond's hydro and storage rules are unpublished.

## Run it

Install the packages as described in the [main README](../README.md), then run from the repository folder:

```
.venv/bin/python five_minute/run_all.py
```

This takes about 2 hours on 4 processor cores and needs about 0.7 GB of disk space for dispatch arrays. For a short test, this runs the first two weeks of one case in about half a minute:

```
.venv/bin/python five_minute/src/five_simulate.py today uniform 5 2
```

The 5-minute input is included in `data/`. To rebuild it, install `scipy`, then run `src/download.py` and `five_minute/src/five_prep.py`.

## Files

| Path | Content |
|---|---|
| `src/five_simulate.py` | Single-region and five-region runs at 5 or 30 minutes, using `../src/model.py` |
| `src/five_run.py` | All cases |
| `src/five_compare.py`, `src/five_plot.py` | Comparison, dispatch checks and chart |
| `src/five_prep.py` | Rebuilds the 5-minute input |
| `data/nem5.parquet` | Input by state, MW. `sumdem_` is demand built from metered generation and flows; `roofvar_` is rooftop with solar farm variation |
| `results/comparison.csv`, `results/checks.txt` | Summary and checks |
| `results/<links>_<siting>_<minutes>.csv` | Results by week; `one` is the single region |

## Data credit

Source data: Australian Energy Market Operator (AEMO), NEMWEB. © AEMO, used under AEMO's copyright permission. Data files: [NEM 2050 explorer](https://nemdata.gencost2050.au/developers), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes made: short gaps interpolated, rooftop solar interpolated from half-hourly values, and demand recalculated as described above. Not reviewed or endorsed by AEMO. The data are not covered by the MIT licence. Keep this credit with any copy of the data.
