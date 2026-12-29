"""Yearly source files -> 5-minute series by region (MW), with rooftop interpolated from half-hourly estimates.
Needs scipy, and the yearly source files from the repository's src/download.py.
Gaps are interpolated. Half-hour means are then matched to the half-hourly input, so both runs use the same energy."""

import json
import numpy as np
import pandas as pd
from scipy.linalg import solve_banded
from five_paths import DATA5
from paths import DATA, RAW

R = ["nsw", "qld", "vic", "sa", "tas"]
h = pd.read_parquet(DATA)
ix5 = pd.date_range(h.index[0], periods=len(h) * 6, freq="5min")


def load(s, r):
    p = []
    for y in range(2020, 2027):
        j = json.load(open(RAW / f"{s}-{r}-{y}.json"))
        v = np.array([np.nan if x is None else x for x in j["values"]], float)
        p.append(pd.Series(v, pd.date_range(j["first_day"], periods=len(v), freq="5min")))
    x = pd.concat(p)
    return x[~x.index.duplicated()].reindex(ix5).interpolate(limit=72).fillna(0).values


def match(x, m, positive):
    """Shift each half hour so that its mean equals m; where a series cannot be negative, scale instead if the shift would make it so."""
    b = x.reshape(-1, 6)
    s = b + (m - b.mean(1))[:, None]
    if positive:
        bad = s.min(1) < 0
        mu = b[bad].mean(1)
        s[bad] = np.where(mu[:, None] > 0, b[bad] * (m[bad] / np.where(mu > 0, mu, 1))[:, None], m[bad][:, None])
    return s.ravel()


def smooth(m, positive=True):
    """Linear between half-hour midpoints, with half-hour means kept equal to m and no negative values."""
    n = len(m)
    t = (np.arange(6) + 0.5) / 6 - 0.5  # position of each 5-minute midpoint from the half-hour midpoint
    w = np.abs(t).sum() / 6 / 2  # weight each neighbour has in the half-hour mean
    A = np.zeros((3, n))
    A[0, 1:] = A[2, :-1] = w
    A[1] = 1 - 2 * w
    A[1, [0, -1]] = 1 - w
    k = solve_banded((1, 1), A, m)
    k = np.maximum(k, 0) if positive else k
    x = np.interp(np.arange(n * 6), np.arange(n) * 6 + 2.5, k)
    return match(x, m, positive)


if __name__ == "__main__":
    out = {}
    fix = {}
    for r in R:
        g = {
            s: load(s, r)
            for s in ("wind", "solar", "hydro", "coal", "gas", "other", "battery", "charging", "net_imports")
        }
        dem = sum(g.values())
        for s, v in (("demand", dem), ("wind", g["wind"]), ("solar", g["solar"]), ("hydro", g["hydro"])):
            m = h[f"{s}_{r}"].values
            c = match(v.copy(), m, s in ("wind", "solar"))
            fix[f"{s}_{r}"] = (int((abs(v.reshape(-1, 6).mean(1) - m) > 0.5).sum()), round(abs(c - v).max(), 1))
            out[f"{s}_{r}"] = c
        # AEMO's 5-minute regional demand supplies the shape inside the half hour. The sum of metered output and
        # scheduled flows has timing mismatches between its parts, kept as sumdem_ for a sensitivity.
        out[f"sumdem_{r}"] = out[f"demand_{r}"]
        a = load("demand", r)
        a30 = a.reshape(-1, 6).mean(1)
        m = h[f"demand_{r}"].values
        out[f"demand_{r}"] = match(a + smooth(m - a30, False), m, False)
        roof = smooth(h[f"rooftop_{r}"].values)
        out[f"rooftop_{r}"] = roof
        # bounding case: rooftop given the same relative departures from a smooth path as the state's solar farms
        ss = smooth(h[f"solar_{r}"].values)
        cap = h[f"solar_{r}"].rolling(48 * 30, min_periods=1).max().repeat(6).values
        ok = ss > 0.05 * cap
        rel = np.where(ok, out[f"solar_{r}"] / np.where(ok, ss, 1), 1)
        out[f"roofvar_{r}"] = match(roof * np.clip(rel, 0, 2), h[f"rooftop_{r}"].values, True)
    d = pd.DataFrame(out, index=ix5)
    keep = [c for c in d.columns if not c.startswith("hydro")]
    s = d.loc["2021-08-25":, keep].astype("f4")  # the simulation starts on this date
    s.to_parquet(
        DATA5,
        compression="zstd",
        compression_level=19,
        use_dictionary=False,
        column_encoding={c: "BYTE_STREAM_SPLIT" for c in keep},
    )
    print("half hours needing more than 0.5 MW adjustment, and largest adjustment MW:", fix)
    k = d.values.reshape(len(h), 6, -1).mean(1)
    for i, c in enumerate(d.columns):
        if c in h:
            assert abs(k[:, i] - h[c].values).max() < 0.01, c
    print("max |5-min step| MW, roof", d.filter(like="rooftop").diff().abs().max().round(0).to_dict())
    print("mean |5-min step|", d.diff().abs().mean().round(1).to_dict())
