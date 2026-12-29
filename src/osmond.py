"""Single-region run: inputs, weekly scale factors, 7-day runs and summary against Osmond's published figures."""

import numpy as np
import pandas as pd
from model import *
from paths import DATA, RESULTS, WORK

d = pd.read_parquet(DATA)
R = ["nsw", "qld", "vic", "sa", "tas"]
START = pd.Timestamp("2021-08-25")
YR = 17520
G = {s: d[[f"{s}_{r}" for r in R]].values for s in ("wind", "solar", "rooftop", "hydro", "demand")}
DEM = G["demand"] + G["rooftop"]
i0 = d.index.get_loc(START)
NW = (len(d) - i0) // 336
TGT = dict(wind=0.60, solar=0.20, rooftop=0.25)


def factors(i, ref="year"):
    """Scale factor for the week starting at step i: target share of the previous 365 days' demand over that period's actual output."""
    D = DEM[i - YR : i].sum()
    a, m = (i - YR, 1) if ref == "year" else (i - 1344, YR / 1344)
    return {k: TGT[k] * D / (G[k][a:i].sum() * m) for k in TGT}


def run1(star=0.6, start="carry", wk=range(NW), f1=24.0, f2=16.0, rte=0.9, lam=None, P=24e3, E=120e3):
    import model

    if lam is not None:
        model.LAM = lam
    w = Window(1, int(max(f1, f2) * 2), 0.5, [P], [E], [200], [6000], [], star, rte)
    soc = np.array([0.5 * E if start == "carry" else start * E])
    rows = []
    X = []
    for n in wk:
        i = i0 + 336 * n
        f = factors(i)
        v = sum(f[k] * G[k][i : i + 336].sum(1) for k in f)
        D = DEM[i : i + 336].sum(1)
        if start != "carry":
            soc = np.array([start * E])
        x, soc = week(w, (D - v)[:, None], soc, f1 if d.index[i] < pd.Timestamp("2025-06-01") else f2)
        rows.append(
            dict(
                week=n + 1,
                start=d.index[i],
                dem=D.sum() / 2e3,
                vre=v.sum() / 2e3,
                other=x[:, 1].sum() / 2e3,
                peak=x[:, 1].max(),
                hydro=x[:, 0].sum() / 2e3,
                spill=x[:, 2].sum() / 2e3,
                soc_end=soc[0],
                n_other=(x[:, 1] > 1).sum(),
                **{"f_" + k: f[k] for k in f},
            )
        )
        X.append(x)
    return pd.DataFrame(rows), np.vstack(X)


PUB = {147: (18.6, 8999), 144: (17.5, 6817), 148: (15.1, 7900), 97: (10.7, 9043), 195: (10.6, 6299)}


def summ(t):
    a = t[t.week <= 209]
    o = dict(
        ren=100 - 100 * a.other.sum() / a.dem.sum(),
        curt=100 * a.spill.sum() / a.vre.sum(),
        peak=a.peak.max() / 1e3,
        hydroTWh=a.hydro.sum() / 1e3 / len(a) * 52.14,
    )
    for y in range(4):
        b = a[(a.week > 52 * y) & (a.week <= 52 * (y + 1))]
        o[f"y{y+1}"] = 100 * b.other.sum() / b.dem.sum()
    for w in PUB:
        b = t[t.week == w].iloc[0]
        o[f"w{w}"] = round(100 * b.other / b.dem, 1)
    return o
