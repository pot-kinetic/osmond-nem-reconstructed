# Weekly NEM simulation in Excel

`osmond-nem-model.xlsx` calculates the single-region simulation with live formulas: 278 weeks from 25 August 2021 at 30-minute steps. Edit the yellow cells on the Model sheet to change the wind, solar, storage, hydro and foresight settings. The data, scaling, limits and sources are described in the [main README](../README.md). It is not David Osmond's code, and he has not reviewed it.

To download it, open the file on GitHub and select "Download raw file".

## Difference from the Python and R versions
Those versions solve an optimisation at every half-hour. The workbook uses a fixed rule with the same foresight and limits:

1. If storage would run out inside the visible hours even with hydro at maximum, other plant starts early at a constant rate that just avoids it.
2. Hydro runs at minimum if storage will fill inside the visible hours without more hydro, otherwise at maximum.
3. Storage takes any surplus and meets any deficit, within its limits. Other plant meets what is left.

"Other" is demand not met by wind, solar, hydro or storage.

| 209 weeks from 25 August 2021 | Workbook | Optimiser | Osmond |
|---|---|---|---|
| "Other", % of demand | 1.39 | 1.31 | 1.5 |
| Curtailment, % of wind and solar output | 16.0 | 15.8 | about 16 |
| Hydro, TWh/yr | 13.8 | 13.5 | about 15 |

Over 278 weeks the weekly "other" differs from the optimiser by 0.06 percentage points on average (mean absolute) and 0.65 at most.

The rule is less accurate with small storage. "Other", % of demand, 209 weeks, with one setting changed at a time:

| Setting | Workbook | Optimiser | Largest weekly difference, points |
|---|---|---|---|
| Storage energy 60 GWh | 3.02 | 2.44 | 2.14 |
| Storage energy 240 GWh | 0.72 | 0.72 | 0.14 |
| Storage power 12 GW | 1.56 | 1.44 | 0.83 |
| Wind target 50% | 2.17 | 2.05 | 0.95 |
| Wind target 70% | 0.90 | 0.83 | 0.69 |
| Round-trip efficiency 80% | 1.58 | 1.50 | 0.65 |

## Limitations
- The five-region cases need the optimiser. Their results are stored in the All cases sheet and do not recalculate.
- The workbook has about 1.3 million formulas. In LibreOffice the file opened in about 13 seconds, a change of setting took about 4 seconds, and there were no errors. It has not been tested in Microsoft Excel.
- The limitations in the main README also apply.

## Rebuild it
From the repository folder, with the environment in the main README:

```
.venv/bin/pip install xlsxwriter
.venv/bin/python excel/accuracy.py    # optional, about 1 minute; reruns the optimiser for the table above
.venv/bin/python excel/build.py       # about 1 minute
```

`rule.py` is the same rule in Python. It supplies the values stored with the formulas.
