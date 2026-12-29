"""5-minute versions of the single-region and five-region runs. Same rules, scale factors and foresight as the half-hourly runs.
Every step in the 24 h window is 5 minutes long and the window is solved again every 5 minutes."""

import sys
import time
from five_paths import DATA5, RESULTS5, WORK5
import regions as g
import model
from osmond import *

model.LAM = 500.0
d5 = pd.read_parquet(DATA5).astype(float)
S5 = {s: d5[[f"{s}_{r}" for r in R]].values for s in ("wind", "solar", "rooftop", "roofvar", "demand", "sumdem")}
Z = lambda a: a.reshape(-1, 6, a.shape[1]).mean(1)


def series(n, res, roof="rooftop", dem="demand"):
    """Weekly supply and demand arrays at the resolution asked for. Scale factors always come from half-hourly energy."""
    i = i0 + 336 * n
    f = factors(i)
    q = slice(336 * n * 6, 336 * (n + 1) * 6)  # the 5-minute file starts at week 1
    v = {"wind": S5["wind"][q], "solar": S5["solar"][q], "rooftop": S5[roof][q]}
    v = {k: a * f[k] for k, a in v.items()}
    D = S5[dem][q] + S5[roof][q]
    if res == 30:
        v = {k: Z(a) for k, a in v.items()}
        D = Z(D)
    return i, v, D


def run(link, build="uniform", res=5, weeks=None, roof="rooftop", dem="demand", tag=""):
    """link 'one' is the single region."""
    t0 = time.time()
    dt = res / 60
    ds = DEM[i0:].sum(0) / DEM[i0:].sum()
    m = ds * np.array([1, 1, 1, 1, 0])
    m /= m.sum()
    one = link == "one"
    k = 1 if one else 5
    P, E = (np.array([24e3]), np.array([120e3])) if one else (24e3 * ds, 120e3 * ds)
    w = (
        Window(1, round(24 / dt), dt, P, E, [200], [6000], [], 1.0)
        if one
        else Window(5, round(24 / dt), dt, P, E, 200 * g.HMAX / 6000, g.HMAX, g.LINKS[link], 1.0)
    )
    soc = 0.5 * E
    inflow = g.HSH * 15e6 / 52.14
    bank0 = inflow * 26
    bank = bank0.copy()
    nm = f"{link}_{build}_{res}{tag}"
    rows, X = [], []
    for n in range(NW) if weeks is None else weeks:
        i, act, D = series(n, res, roof, dem)
        if build == "state":
            for q, sh in (("wind", ds), ("solar", m)):
                a = G[q][i - YR : i].sum(0)
                act[q] = act[q] * np.where(a > 0, sh * a.sum() / np.maximum(a, 1), 0)
        v = sum(act.values())
        if one:
            D, v = D.sum(1, keepdims=True), v.sum(1, keepdims=True)
        else:
            bank = bank + inflow
            model.hydro_cost(w, np.clip(20 - 10 * bank / np.maximum(bank0, 1), 5, 20))
        x, soc = week(
            w, D - v, soc, 24.0 if d.index[i] < pd.Timestamp("2025-06-01") else 16.0, None if one else bank.copy()
        )
        if not one:
            bank = bank - x[:, :5].sum(0) * dt
        c = lambda j: x[:, j * k : (j + 1) * k]
        rows.append(
            dict(
                week=n + 1,
                start=d.index[i],
                dem=D.sum() * dt / 1e3,
                vre=v.sum() * dt / 1e3,
                other=c(1).sum() * dt / 1e3,
                peak=c(1).sum(1).max(),
                hydro=c(0).sum() * dt / 1e3,
                spill=c(2).sum() * dt / 1e3,
                charge=c(3).sum() * dt / 1e3,
                discharge=c(4).sum() * dt / 1e3,
                bal=abs(c(0) + c(1) - c(2) - c(3) + c(4) - (D - v)).max() if one else np.nan,
                **({f"o_{r}": c(1)[:, j].sum() * dt / 1e3 for j, r in enumerate(R)} if k == 5 else {}),
                **({f"d_{r}": D[:, j].sum() * dt / 1e3 for j, r in enumerate(R)} if k == 5 else {}),
            )
        )
        X.append(x.astype("f4"))
        if len(rows) % 20 == 0:
            print(nm, len(rows), round(time.time() - t0), flush=True)
    t = pd.DataFrame(rows)
    t.to_csv(RESULTS5 / f"{nm}.csv", index=False)
    np.save(WORK5 / f"{nm}.npy", np.vstack(X))
    a = t[t.week <= 209]
    print(
        "DONE",
        nm,
        "other % 209wk",
        round(100 * a.other.sum() / a.dem.sum(), 3),
        "sec",
        round(time.time() - t0),
        flush=True,
    )
    return t


if __name__ == "__main__":  # example: five_simulate.py today uniform 5 2 runs the first two weeks of one case
    a = sys.argv[1:]
    k = int(a[3]) if len(a) > 3 else None
    run(a[0], a[1], int(a[2]), range(k) if k else None, tag=f"_first{k}" if k else "")
