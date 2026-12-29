"""Collect every case into results/summary.csv."""

from osmond import *

r = []
for nm in ["base_weeks", "base_weeks_half"] + sorted(p.name for p in RESULTS.glob("r_*.csv")):
    t = pd.read_csv(RESULTS / (nm if nm.endswith("csv") else nm + ".csv"), parse_dates=["start"])
    a = t[t.week <= 209]
    o = 100 * a.other / a.dem
    ys = [
        100 * a[(a.week > 52 * y) & (a.week <= 52 * (y + 1))].pipe(lambda b: b.other.sum() / b.dem.sum())
        for y in range(4)
    ]
    w = o.idxmax()
    r.append(
        dict(
            case=nm,
            other=100 * a.other.sum() / a.dem.sum(),
            TWhyr=a.other.sum() / 1e3 / 209 * 52.14,
            ymin=min(ys),
            ymax=max(ys),
            worst=o.max(),
            worst_wk=a.start[w].date(),
            peak=a.peak.max() / 1e3,
            p99=a.peak.quantile(0.99) / 1e3,
            curt=100 * a.spill.sum() / a.vre.sum(),
            hyd=a.hydro.sum() / 209 * 52.14 / 1e3,
            all278=100 * t.other.sum() / t.dem.sum(),
            later=(lambda b: 100 * b.other.sum() / b.dem.sum())(t[t.week > 209]),
            last52=(lambda b: 100 * b.other.sum() / b.dem.sum())(t[t.week > 226]),
            **({q: 100 * a["o_" + q].sum() / a["d_" + q].sum() for q in R} if "o_nsw" in t else {}),
            **({"pk_" + q: t["p_" + q].max() / 1e3 for q in R} if "p_nsw" in t else {})
        )
    )
r = pd.DataFrame(r)
r.to_csv(RESULTS / "summary.csv", index=False)
print(r.round(2).T.to_string())
j = len(d) - YR
print(
    "QLD wind share last 12 months",
    G["wind"][j:].sum(0) / G["wind"][j:].sum(),
    "demand share",
    DEM[j:].sum(0) / DEM[j:].sum(),
)
x = np.load(WORK / "x_base.npy")
a = x[: 209 * 336]
D = DEM[i0 : i0 + 209 * 336].sum()
print(
    "storage share of demand",
    a[:, 4].sum() / D,
    "hydro",
    a[:, 0].sum() / D,
    "frac time spill",
    (a[:, 2] > 1).mean(),
    "CF other",
    a[:, 1].mean() / a[:, 1].max(),
)
b = pd.read_csv(RESULTS / "base_weeks.csv")
print(b[b.week.isin([97, 144, 147, 148, 195, 198, 199, 200])][["week", "start", "other", "dem", "peak"]])
