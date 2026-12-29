"""Rule-based dispatch, the same arithmetic as the formulas in the workbook. Single region, all weeks."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from osmond import *  # noqa: E402  (input data, first step i0, number of weeks NW)

# wind, solar, roof: target shares of demand. P, hmin, hmax: GW. E: GWh. f1, f2: hours of foresight.
DEFAULT = dict(
    wind=0.60, solar=0.20, roof=0.25, P=24.0, E=120.0, rte=0.9, hmin=0.2, hmax=6.0, f1=24, f2=16, start=0.5, reset=0
)
T = NW * 336
idx = d.index[i0 : i0 + T]
raw = dict(
    D=DEM[i0 : i0 + T].sum(1),
    W=G["wind"][i0 : i0 + T].sum(1),
    S=G["solar"][i0 : i0 + T].sum(1),
    R=G["rooftop"][i0 : i0 + T].sum(1),
)
raw = {k: np.round(v, 1) for k, v in raw.items()}
yr = lambda a: [a[i0 + 336 * w - YR : i0 + 336 * w].sum() / 2e6 for w in range(NW)]  # TWh
py = np.round(np.array([yr(DEM), yr(G["wind"]), yr(G["solar"]), yr(G["rooftop"])]), 6)


def simulate(**changes):
    """Returns V, one row per half-hour: charge at start, planned other, planned hydro, discharge, charge, hydro, other, curtailment."""
    S = {**DEFAULT, **changes}
    fac = np.array([S["wind"], S["solar"], S["roof"]])[:, None] * py[0] / py[1:]
    fr = np.repeat(fac, 336, 1)
    vre = fr[0] * raw["W"] + fr[1] * raw["S"] + fr[2] * raw["R"]
    net = raw["D"] - vre
    P, E, hm, hx, eta = S["P"] * 1e3, S["E"] * 1e3, S["hmin"] * 1e3, S["hmax"] * 1e3, S["rte"] ** 0.5
    left = 336 - np.arange(T) % 336
    hrs = np.where(idx < pd.Timestamp("2025-06-01"), S["f1"], S["f2"]) * np.where(left > 48, 1, left / 48)
    see = np.maximum(1, np.minimum(np.floor(hrs * 2 + 0.5), left)).astype(int)

    def cum(h):
        return np.cumsum(np.where(net < h, np.minimum(h - net, P) * eta, -np.minimum(net - h, P) / eta) * 0.5)

    J = cum(hm)
    K = cum(hx)
    J0 = np.r_[0, J]
    K0 = np.r_[0, K]
    V = np.zeros((T, 8))
    s = S["start"] * E
    for t in range(T):
        if S["reset"] and t % 336 == 0:
            s = S["start"] * E
        n = see[t]
        a = s + K0[t + 1 : t + n + 1] - K0[t]
        M = 0.0 if a.min() >= -0.001 else (-a / np.arange(1, n + 1)).max() * eta / 0.5
        N = hm if M == 0 and s + J0[t + 1 : t + n + 1].max() - J0[t] >= E - 0.001 else hx
        X = net[t] - N - M
        dis = max(0, min(X, P, s * eta / 0.5))
        ch = max(0, min(-X, P, (E - s) / eta / 0.5))
        sur = max(0, -X - ch)
        oth = max(0, M + max(0, X - dis) - sur)
        hy = N - min(N - hm, max(0, sur - M))
        cu = max(0, sur - M - (N - hm))
        s2 = min(E, max(0, s + ch * eta * 0.5 - dis / eta * 0.5))
        V[t] = s, M, N, dis, ch, hy, oth, cu
        s = s2
    end = np.r_[V[1:, 0], s]
    if S["reset"]:
        end = np.minimum(E, np.maximum(0, V[:, 0] + V[:, 4] * eta * 0.5 - V[:, 3] / eta * 0.5))
    return dict(S=S, fac=fac, vre=vre, net=net, see=see, J=J, K=K, V=V, end=end, P=P, E=E, hm=hm, hx=hx, eta=eta)
