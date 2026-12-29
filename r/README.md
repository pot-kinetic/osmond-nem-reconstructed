# Weekly NEM simulation in R

R version of this repository's Python reconstruction of David Osmond's weekly simulation of the National Electricity Market (NEM), with the same 30-minute data, method and cases. The method, link limits, sources and limitations are described in the [main README](../README.md). It is not Osmond's code, and he has not reviewed it.

## Run it
In R:

```r
install.packages(c("highs", "nanoparquet"))
```

Then, from this folder (`r/`):

```
Rscript osmond_nem.R          # all 18 cases, about 12 minutes on 4 processor cores
Rscript osmond_nem.R single   # four single-region cases, about 1 minute
```

In RStudio, set the working directory to this folder and source `osmond_nem.R`. Results are written to `results/`, replacing the files there. Tested with R 4.5.3 on Linux, highs 1.15.1.2 and nanoparquet 0.5.2; not tested on macOS or Windows.

To run one case for part of the period in an R session:

```r
options(osmond.worker = TRUE)   # load the functions without running every case
source("osmond_nem.R")
d <- load_data()
r <- run_case(d, "test", links = "today", siting = "state", weeks = 1:10)
r$weeks
```

![Weekly residual demand and residual demand by case](results/osmond-nem-r.png)

## Agreement with the Python version
Sixteen cases have Python results to compare with. "Other" is demand not met by wind, solar, hydro or storage.

| Quantity | Largest difference, R less Python, any case |
|---|---|
| "Other", four years, % of demand | 0.001 percentage points |
| Curtailment, % of wind and solar output | 0.002 percentage points |
| Hydro | 0.005 TWh/yr |
| Peak "other" | below 0.001 GW |
| "Other" in one week, single region | none (below 1e-12 percentage points) |
| "Other" in one week, five regions | 0.36 percentage points (mean absolute difference 0.008 or less in every case) |

The likely cause of the five-region weekly differences is that some windows have more than one equally good dispatch. The two versions use different releases of the HiGHS solver and arrange the problem differently, so they can select different ones, and the stored energy carried forward then differs slightly.

Checks recomputed from the inputs: the largest error in power balance, storage balance or any limit is below 0.00001 MW or MWh (`results/checks.csv`).

Against Osmond's 173 published weekly results the single-region run gives the same agreement as the Python version: mean absolute difference 0.4 percentage points, largest 4.7.

## Differences from the Python version
- One script covers the simulation, checks, summary, comparisons and chart.
- The scripts that download and prepare the source data were not ported. The R version reads the prepared data in `../data/`.
- Two single-region sensitivities (85% round-trip efficiency, 16 hours of foresight throughout) are saved here; the Python version only prints them.

## Files
| Path | Content |
|---|---|
| `osmond_nem.R` | The model |
| `results/summary.csv` | All cases |
| `results/comparison_with_python.csv`, `results/comparison_with_osmond.csv` | Comparisons |
| `results/base_*.csv`, `results/r_*.csv` | Weekly results by case |
| `results/osmond-nem-r.png` | Chart |

## Licence and data credit
As in the [main README](../README.md).
