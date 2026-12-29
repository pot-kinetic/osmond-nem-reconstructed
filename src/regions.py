"""Five-region version. Same rules, storage, scaling and foresight as the single-node run; adds transfer limits, and hydro water by state."""

import time
from osmond import *
import model
from multiprocessing import Pool

model.LAM = 500.0
N, Q, V, S, T = range(5)


def links(pec):
    """Transfer limits in MW as (from, to, forward, reverse). pec: Project EnergyConnect limit, NSW-SA."""
    return [
        (N, Q, 1000.0, 1600.0),  # QNI and Terranora
        (V, N, 1000.0, 400.0),
        (S, V, 850.0, 870.0),  # Heywood and Murraylink
        (N, S, pec, pec),
        (T, V, 594.0, 478.0),  # Basslink
    ]


LINKS = dict(
    unlimited=[(a, b, 1e5, 1e5) for a, b, _, _ in links(0.0)],
    none=[],
    pec150=links(150.0),  # EnergyConnect limit in October 2026
    today=links(350.0),  # highest EnergyConnect flow each way, November and December 2026
    pec650=links(650.0),  # EnergyConnect fully commissioned
    planned=links(650.0) + [(V, N, 1890.0, 1670.0), (T, V, 750.0, 750.0)],  # plus VNI West and Marinus Stage 1
    # highest 5-minute flows on each link, 1 October to 28 December 2026 (upper bound on today's network)
    highflow=[
        (N, Q, 982.0, 1538.0),
        (V, N, 1757.0, 1531.0),
        (S, V, 836.0, 818.0),
        (N, S, 350.0, 350.0),
        (T, V, 597.0, 478.0),
    ],
)
HSH = np.array([2.46645557, 0.88652139, 3.11063358, 0, 8.53638945])
HSH /= HSH.sum()  # natural-inflow energy by state, 2026 ISP outlook 2026-27 (pumped output excluded)
HMAX = np.array([1991.2, 136.3, 1975.7, 0, 1896.8])
HMAX *= 6000 / HMAX.sum()


def run5(link, build="uniform", water=True):
    t0 = time.time()
    W = np.zeros((0, 5))
    ds = DEM[i0:].sum(0) / DEM[i0:].sum()
    m = ds * np.array([1, 1, 1, 1, 0])
    m /= m.sum()
    P, E = 24e3 * ds, 120e3 * ds
    w = Window(5, 48, 0.5, P, E, 200 * HMAX / 6000, HMAX, LINKS[link], 1.0)
    soc = 0.5 * E
    inflow = HSH * 15e6 / 52.14
    bank0 = inflow * 26
    bank = bank0.copy()  # store: starts at half a year's inflow, refilled at 15 TWh/yr (Osmond's annual figure)
    rows = []
    X = []
    for n in range(NW):
        i = i0 + 336 * n
        f = factors(i)
        s = slice(i, i + 336)
        act = {k: G[k][s] * f[k] for k in f}
        if build == "state":  # same NEM energy per technology, sited in proportion to each state's demand
            for k, sh in (("wind", ds), ("solar", m)):
                a = G[k][i - YR : i].sum(0)
                g = np.where(a > 0, sh * a.sum() / np.maximum(a, 1), 0)
                act[k] = act[k] * g
        v = sum(act.values())
        D = DEM[s]
        bank = bank + inflow
        W = np.append(W, [bank / np.maximum(bank0, 1)], 0)
        if water:
            model.hydro_cost(
                w, np.clip(20 - 10 * bank / np.maximum(bank0, 1), 5, 20)
            )  # water value rises from 10 to 20 as the store empties; above ~14 it no longer refills batteries

        x, soc = week(
            w, D - v, soc, 24.0 if d.index[i] < pd.Timestamp("2025-06-01") else 16.0, bank.copy() if water else None
        )
        bank -= x[:, :5].sum(0) / 2
        rows.append(
            dict(
                week=n + 1,
                start=d.index[i],
                dem=D.sum() / 2e3,
                vre=v.sum() / 2e3,
                other=x[:, 5:10].sum() / 2e3,
                peak=x[:, 5:10].sum(1).max(),
                hydro=x[:, :5].sum() / 2e3,
                spill=x[:, 10:15].sum() / 2e3,
                **{f"o_{r}": x[:, 5 + j].sum() / 2e3 for j, r in enumerate(R)},
                **{f"d_{r}": D[:, j].sum() / 2e3 for j, r in enumerate(R)},
                **{f"h_{r}": x[:, j].sum() / 2e3 for j, r in enumerate(R)},
                **{f"p_{r}": x[:, 5 + j].max() for j, r in enumerate(R)},
            )
        )
        X.append(x)
    t = pd.DataFrame(rows)
    nm = f'{link}_{build}_{"water" if water else "free"}'
    t.to_csv(RESULTS / f"r_{nm}.csv", index=False)
    np.save(WORK / f"x_{nm}.npy", np.vstack(X).astype("f4"))
    a = t[t.week <= 209]
    r = dict(
        case=nm,
        ren=100 - 100 * a.other.sum() / a.dem.sum(),
        curt=100 * a.spill.sum() / a.vre.sum(),
        peak=a.peak.max() / 1e3,
        hyd=a.hydro.sum() / 209 * 52.14 / 1e3,
        **{q: 100 * a["o_" + q].sum() / a["d_" + q].sum() for q in R},
        minstore=min(W[:, [0, 1, 2, 4]].min(0).round(2)),
        sec=time.time() - t0,
    )
    print({k: v if isinstance(v, str) else round(float(v), 2) for k, v in r.items()}, flush=True)
    return r


if __name__ == "__main__":
    print(dict(zip(R, HSH.round(3))), dict(zip(R, HMAX.round())))
    J = [(k, b, True) for k in ("today", "pec150", "pec650", "planned", "highflow") for b in ("uniform", "state")]
    J += [
        ("unlimited", "uniform", True),
        ("none", "uniform", True),
        ("today", "uniform", False),
        ("today", "state", False),
    ]
    Pool(4).starmap(run5, J, chunksize=1)
