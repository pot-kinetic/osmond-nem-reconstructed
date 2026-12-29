"""Raw yearly 5-minute files -> half-hourly means by region (MW). Gaps filled by interpolation."""

import json
import numpy as np
import pandas as pd
from paths import DATA, RAW

R = ["nsw", "qld", "vic", "sa", "tas"]
out = {}
for s in ["wind", "solar", "rooftop", "hydro", "demand", "net_imports", "coal", "gas", "other", "battery", "charging"]:
    for r in R:
        p = []
        for y in range(2020, 2027):
            j = json.load(open(RAW / f"{s}-{r}-{y}.json"))
            v = np.array([np.nan if x is None else x for x in j["values"]], float)
            v = v.reshape(-1, j["a_day"] // 48)
            v = pd.DataFrame(v).mean(axis=1).values
            p.append(pd.Series(v, pd.date_range(j["first_day"], periods=len(v), freq="30min")))
        x = pd.concat(p)
        x = x[~x.index.duplicated()]
        out[f"{s}_{r}"] = x.asfreq("30min")
d = pd.DataFrame(out)
n = d.isna().sum()
print(n[n > 0])
d = d[:"2026-12-28 23:30"].interpolate(limit=12).fillna(0)
for (
    r
) in (
    R
):  # demand as OpenElectricity counts it: all generation less charging and pumping, plus net imports; AEMO's scheduled demand kept as sched_
    d[f"sched_{r}"] = d[f"demand_{r}"]
    d[f"demand_{r}"] = d[
        [f"{s}_{r}" for s in ("wind", "solar", "hydro", "coal", "gas", "other", "battery", "charging")]
    ].sum(axis=1) + (d[f"net_imports_{r}"])
d[[f"{s}_{r}" for s in ("demand", "wind", "solar", "rooftop", "hydro") for r in R]].to_parquet(DATA, compression="zstd")
g = lambda s: d[[f"{s}_{r}" for r in R]].sum(axis=1)
D = g("demand") + g("rooftop")
print(
    pd.DataFrame({"demand+rooftop": D, **{s: g(s) for s in ("wind", "solar", "rooftop", "hydro")}}).resample("YE").sum()
    / 2e6
)
print("peak week 31 Jan 2022", D["2022-01-31"].max(), "peak 16 Dec 2024", D["2024-12-16"].max())
