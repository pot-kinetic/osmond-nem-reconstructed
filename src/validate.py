"""Compare the single-region run with Osmond's published weekly results. Writes results/weekly_comparison.csv."""

import numpy as np
import pandas as pd
from paths import RESULTS, ROOT

b = pd.read_csv(RESULTS / "base_weeks.csv")
b["model_pct"] = 100 - 100 * b.other / b.dem
p = pd.read_csv(ROOT / "data" / "osmond_weekly_results.csv")
m = p.merge(b[["week", "model_pct", "hydro"]], on="week").rename(columns={"hydro": "model_hydro_GWh"})
m["difference"] = m.model_pct - m.renewable_pct
m.round(3).to_csv(RESULTS / "weekly_comparison.csv", index=False)


def stats(q):
    e = q.difference
    return dict(weeks=len(q), mean_abs=e.abs().mean(), mean=e.mean(), largest=e.abs().max())


below = m[m.renewable_pct < 99.95]
groups = {
    "100%": m[m.renewable_pct >= 99.95],
    "95 to 99.9%": below[below.renewable_pct >= 95],
    "below 95%": below[below.renewable_pct < 95],
    "all": m,
}
if __name__ == "__main__":
    print(pd.DataFrame({k: stats(g) for k, g in groups.items()}).T.round(2).to_string())
    print("weeks below 100%: correlation", np.corrcoef(below.renewable_pct, below.model_pct)[0, 1].round(3))
    print("within 2.05 points:", (below.difference.abs() <= 2.05).sum(), "of", len(below))
    f = pd.read_csv(ROOT / "data" / "osmond_four_week_results.csv")
    s = lambda r: (lambda z: 100 - 100 * z.other.sum() / z.dem.sum())(b[b.week.between(r.first_week, r.last_week)])
    e = f.apply(s, axis=1) - f.renewable_pct
    print("four-week averages:", len(f), "mean absolute", e.abs().mean().round(2), "largest", e.abs().max().round(2))
    b["cum"] = 100 - 100 * b.other.cumsum() / b.dem.cumsum()
    e = (lambda z: z.cum - z.cumulative_pct)(p.merge(b[["week", "cum"]], on="week").dropna(subset=["cumulative_pct"]))
    print("cumulative share: mean difference", e.mean().round(2), "largest", e.max().round(2))
