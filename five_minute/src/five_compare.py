"""Compare 5-minute with half-hourly runs, check the 5-minute dispatch, and describe 5-minute changes in residual demand."""

from five_simulate import *

RES = RESULTS5
C = [
    ("one", "uniform"),
    ("unlimited", "uniform"),
    ("today", "uniform"),
    ("today", "state"),
    ("planned", "uniform"),
    ("planned", "state"),
    ("none", "uniform"),
]
C = [
    c
    for c in C
    if (RES / f"{c[0]}_{c[1]}_5.csv").exists()
    and (RES / f"{c[0]}_{c[1]}_30.csv").exists()
    and len(pd.read_csv(RES / f"{c[0]}_{c[1]}_5.csv")) == NW
]
share = lambda a: 100 * a.other.sum() / a.dem.sum()


def row(nm, base):
    t, b = pd.read_csv(RES / f"{nm}.csv"), pd.read_csv(RES / f"{base}.csv")
    a, c = t[t.week <= 209], b[b.week <= 209]
    dw = 100 * (t.other / t.dem - b.other / b.dem)
    y = lambda q: 52.14 / 209 / 1e3 * q.sum()
    return dict(
        case=nm,
        other5=share(a),
        other30=share(c),
        last52_5=share(t[t.week > 226]),
        last52_30=share(b[b.week > 226]),
        wk_mean_abs=dw.abs().mean(),
        wk_min=dw.min(),
        wk_max=dw.max(),
        wk_max_week=int(t.week[dw.abs().idxmax()]),
        curt5=100 * a.spill.sum() / a.vre.sum(),
        curt30=100 * c.spill.sum() / c.vre.sum(),
        hydro5=y(a.hydro),
        hydro30=y(c.hydro),
        dis5=y(a.discharge),
        dis30=y(c.discharge),
        peak5=t.peak.max() / 1e3,
        peak30=b.peak.max() / 1e3,
        dem_diff=100 * (t.dem.sum() / b.dem.sum() - 1),
    )


r = [row(f"{a}_{b}_5", f"{a}_{b}_30") for a, b in C]
for nm, base in (
    ("one_uniform_5_roofvar", "one_uniform_30"),
    ("one_uniform_5_sumdem", "one_uniform_30"),
    ("today_uniform_5_roofvar", "today_uniform_30"),
):
    if (RES / f"{nm}.csv").exists():
        r.append(row(nm, base))
r = pd.DataFrame(r)
r.round(4).to_csv(RES / "comparison.csv", index=False)
print(r.round(3).T.to_string())

# agreement of the half-hourly runs here with the published repository
for a, b in C:
    p = RESULTS / ("base_weeks.csv" if a == "one" else f"r_{a}_{b}_water.csv")
    x, z = pd.read_csv(RES / f"{a}_{b}_30.csv"), pd.read_csv(p)
    print("repository difference, points", a, b, round(share(x[x.week <= 209]) - share(z[z.week <= 209]), 4))

# dispatch checks
ds = DEM[i0:].sum(0) / DEM[i0:].sum()
m = ds * np.array([1, 1, 1, 1, 0])
m /= m.sum()
for a, b in C:
    x = np.load(WORK5 / f"{a}_{b}_5.npy").astype(float)
    k = 1 if a == "one" else 5
    L = [] if a == "one" else g.LINKS[a]
    cap = np.array([q for l in L for q in l[2:]])
    fl = x[:, 6 * k :]
    net = []
    for n in range(NW):
        i, act, D = series(n, 5)
        if b == "state":
            for q, sh in (("wind", ds), ("solar", m)):
                e = G[q][i - YR : i].sum(0)
                act[q] = act[q] * np.where(e > 0, sh * e.sum() / np.maximum(e, 1), 0)
        net.append(D - sum(act.values()))
    net = np.vstack(net)
    net = net.sum(1, keepdims=True) if k == 1 else net
    imp = np.zeros_like(net)
    for j, (p, q, _, _) in enumerate(L):
        f = fl[:, 2 * j] - fl[:, 2 * j + 1]
        imp[:, q] += f
        imp[:, p] -= f
    c = lambda j: x[:, j * k : (j + 1) * k]
    err = c(0) + c(1) - c(2) - c(3) + c(4) + imp - net
    prev = np.vstack([np.full((1, k), np.nan), c(5)[:-1]])
    se = c(5) - prev - (c(3) * 0.9**0.5 - c(4) / 0.9**0.5) / 12
    print(
        "check",
        a,
        b,
        "balance MW",
        abs(err).max().round(3),
        "over limit MW",
        (fl - cap).max().round(3) if len(L) else "-",
        "store MWh",
        np.nanmax(abs(se)).round(3),
        "charge+discharge together MW",
        np.minimum(c(3), c(4)).max().round(2),
    )
    if a == "one":
        N5 = net[:, 0]
        N30 = N5.reshape(-1, 6).mean(1)
        s5 = np.diff(N5)
        print(
            "residual demand 5-min change MW: mean abs",
            abs(s5).mean(),
            "p99.9 abs",
            np.quantile(abs(s5), 0.999),
            "max up",
            s5.max(),
            "max down",
            s5.min(),
        )
        within = N5 - np.repeat(N30, 6)
        print(
            "within half hour departure: mean abs",
            abs(within).mean(),
            "p99.9",
            np.quantile(abs(within), 0.999),
            "max",
            abs(within).max(),
            "max residual demand 5/30",
            N5.max(),
            N30.max(),
        )
        pk = [N5.reshape(-1, 6).max(1).max(), N30.max()]
        for s, dd in (("rooftop", "demand"), ("roofvar", "demand"), ("rooftop", "sumdem")):
            q = np.concatenate([(lambda z: (z[2] - sum(z[1].values())).sum(1))(series(n, 5, s, dd)) for n in range(NW)])
            print(
                " ",
                s,
                dd,
                "mean abs step",
                abs(np.diff(q)).mean().round(0),
                "p99.9",
                np.quantile(abs(np.diff(q)), 0.999).round(0),
                "max",
                abs(np.diff(q)).max().round(0),
            )
        both = c(4)[:, 0] - c(3)[:, 0]
        print(
            "storage net power 5-min change: p99.9",
            np.quantile(abs(np.diff(both)), 0.999).round(0),
            "max",
            abs(np.diff(both)).max().round(0),
        )
