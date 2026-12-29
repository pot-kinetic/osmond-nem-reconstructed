"""Independent checks on the saved five-region dispatch: hourly balance, limits, storage losses."""

from regions import *

for nm, ln in (("today_uniform_water", "today"), ("today_state_water", "today")):
    x = np.load(WORK / f"x_{nm}.npy")
    t = pd.read_csv(RESULTS / f"r_{nm}.csv")
    L = len(LINKS[ln])
    fl = x[:, 30 : 30 + 2 * L]
    cap = np.array([q for l in LINKS[ln] for q in l[2:]])
    imp = np.zeros((len(x), 5))
    for j, (a, b, _, _) in enumerate(LINKS[ln]):
        net = fl[:, 2 * j] - fl[:, 2 * j + 1]
        imp[:, b] += net
        imp[:, a] -= net
    D = DEM[i0 : i0 + len(x)]
    vre = x[:, 10:15] + x[:, 15:20] - x[:, 20:25] - x[:, :5] - x[:, 5:10] - imp + D
    ds = DEM[i0:].sum(0) / DEM[i0:].sum()
    m = ds * np.array([1, 1, 1, 1, 0])
    m /= m.sum()

    def fac(k, n):
        i = i0 + 336 * n
        f = np.full(5, factors(i)[k])
        a = G[k][i - YR : i].sum(0)
        sh = {"wind": ds, "solar": m}.get(k)
        return f if "uniform" in nm or sh is None else f * np.where(a > 0, sh * a.sum() / np.maximum(a, 1), 0)

    act = sum(G[k][i0 : i0 + len(x)] * np.repeat([fac(k, n) for n in range(NW)], 336, 0) for k in TGT)
    print(
        nm,
        "max balance error MW",
        abs(vre - act).max(),
        "link over limit",
        (fl - cap).max().round(2),
        "both ways",
        np.minimum(fl[:, ::2], fl[:, 1::2]).max().round(2),
        "RTE",
        (x[:, 20:25].sum() / x[:, 15:20].sum()).round(3),
    )
    print(
        " share of time at limit",
        {
            f"{R[a]}-{R[b]}": [round(float((fl[:, 2 * j + k] > 0.99 * cap[2 * j + k]).mean()), 2) for k in (0, 1)]
            for j, (a, b, _, _) in enumerate(LINKS[ln])
        },
        "charge+discharge MW",
        np.minimum(x[:, 15:20], x[:, 20:25]).max(),
    )
ds = DEM[i0:].sum(0) / DEM[i0:].sum()
print(
    pd.DataFrame(
        {"demand": ds, **{k: G[k][i0 : i0 + 209 * 336].sum(0) / G[k][i0 : i0 + 209 * 336].sum() for k in TGT}}, index=R
    )
    .round(3)
    .T
)
sc = sum(
    G[k][i0 : i0 + 209 * 336] * np.repeat([factors(i0 + 336 * n)[k] for n in range(209)], 336)[:, None] for k in TGT
)
print("scaled vre / demand", dict(zip(R, (sc.sum(0) / DEM[i0 : i0 + 209 * 336].sum(0)).round(2))))
