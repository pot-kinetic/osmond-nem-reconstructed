"""Rolling-horizon reconstruction of David Osmond's weekly NEM simulation, one node or five regions.
At every step an LP sees `fore` hours ahead (tapering linearly to zero over the last day of each 7-day run) and only its first step is kept.
Objective, in priority order: least 'other' energy; lower peak 'other' inside the window; hold back hydro above its minimum.
star: end-of-window charge (share of capacity) that hydro may be used to protect. All reported runs use 1, which gives 13.5 TWh/yr of hydro.
"""

import numpy as np
import highspy

INF = highspy.kHighsInf
C_OTHER, C_HYDRO, V_LOW, V_HIGH, LAM = 100.0, 10.0, 1.0, 15.0, 50.0


class Window:
    def __init__(s, n, K, dt, P, E, HMIN, HMAX, links, star, rte=0.9, wheel=0.01):
        s.n, s.K, s.dt, s.P, s.E = n, K, dt, np.asarray(P, float), np.asarray(E, float)
        s.hmin, s.hmax = np.asarray(HMIN, float), np.asarray(HMAX, float)
        eta = s.eta = rte**0.5
        L = s.L = len(links)
        B = s.B = 6 * n + 2 * L  # per step: h,o,s,ch,dis,soc per region; forward,back per link
        N = B * K + 1 + n
        rows = 2 * n * K + K + 2 * n
        s.iP = B * K
        s.iV = B * K + 1
        c = np.zeros(N)
        lb = np.zeros(N)
        ub = np.full(N, INF)
        C = []
        ix = lambda k, v, r: k * B + v * n + r
        for k in range(K):
            for r in range(n):
                c[ix(k, 0, r)] = C_HYDRO * dt
                C.append((2 * n * K + K + n + r, ix(k, 0, r), dt))
                c[ix(k, 1, r)] = C_OTHER * dt
                c[ix(k, 3, r)] = 0.02 * dt
                ub[ix(k, 5, r)] = s.E[r]
                row = k * 2 * n + r  # power balance: h+o-s-ch+dis+imports=net demand
                for v, a in ((0, 1), (1, 1), (2, -1), (3, -1), (4, 1)):
                    C.append((row, ix(k, v, r), a))
                row = k * 2 * n + n + r  # charge balance
                C += [(row, ix(k, 5, r), 1), (row, ix(k, 3, r), -eta * dt), (row, ix(k, 4, r), dt / eta)]
                if k:
                    C.append((row, ix(k - 1, 5, r), -1))
                C.append((2 * n * K + k, ix(k, 1, r), 1))
            C.append((2 * n * K + k, s.iP, -1))
            for l, (a, b, f, g) in enumerate(links):
                for d, (x, y, cap) in enumerate(((a, b, f), (b, a, g))):
                    j = k * B + 6 * n + 2 * l + d
                    ub[j] = cap
                    c[j] = wheel * dt
                    C += [(k * 2 * n + x, j, -1), (k * 2 * n + y, j, 1)]
        c[s.iP] = LAM
        for r in range(n):  # end-of-window charge valued V_HIGH up to star*E, V_LOW above
            c[ix(K - 1, 5, r)] -= V_LOW
            c[s.iV + r] = -(V_HIGH - V_LOW)
            ub[s.iV + r] = star * s.E[r]
            C += [(2 * n * K + K + r, s.iV + r, 1), (2 * n * K + K + r, ix(K - 1, 5, r), -1)]
        C.sort(key=lambda t: (t[1], t[0]))
        cols = np.array([t[1] for t in C])
        lp = highspy.HighsLp()
        lp.num_col_ = N
        lp.num_row_ = rows
        lp.col_cost_ = c
        lp.col_lower_ = lb
        lp.col_upper_ = ub
        lp.row_lower_ = np.r_[np.zeros(2 * n * K), np.full(K + 2 * n, -INF)]
        lp.row_upper_ = np.r_[np.zeros(rows - n), np.full(n, INF)]
        lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
        lp.a_matrix_.start_ = np.searchsorted(cols, np.arange(N + 1))
        lp.a_matrix_.index_ = np.array([t[0] for t in C])
        lp.a_matrix_.value_ = np.array([float(t[2]) for t in C])
        h = s.h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("threads", 1)
        h.setOptionValue("presolve", "off")
        h.passModel(lp)
        s.vi = np.array([ix(k, v, r) for k in range(K) for v in (0, 1, 3, 4) for r in range(n)], dtype=np.int32)
        s.li = [k * B + 6 * n + i for k in range(K) for i in range(2 * L)]
        s.lcap = np.array([q for l in links for q in (l[2], l[3])] * K, float)
        s.vi = np.r_[s.vi, np.array(s.li, dtype=np.int32)].astype(np.int32)
        s.ri = np.arange(2 * n * K, dtype=np.int32)
        s.prev = None
        s.wi = np.arange(2 * n * K + K + n, rows, dtype=np.int32)

    def solve(s, net, soc, see, water=None):
        """net[k,r] = demand less wind and solar; only the first `see` steps are visible, the rest are switched off."""
        n, K = s.n, s.K
        on = np.arange(K) < see
        if see != s.prev:
            lo = np.zeros((K, 4, n))
            up = np.zeros((K, 4, n))
            lo[on, 0] = s.hmin
            up[on, 0] = s.hmax
            up[on, 1] = INF
            up[on, 2] = s.P
            up[on, 3] = s.P
            s.h.changeColsBounds(
                len(s.vi),
                s.vi,
                np.r_[lo.ravel(), np.zeros(len(s.lcap))],
                np.r_[up.ravel(), s.lcap * np.repeat(on, 2 * s.L)],
            )
            s.prev = see
        rhs = np.zeros((K, 2, n))
        rhs[on, 0] = net[:see]
        rhs[0, 1] = soc
        rhs = rhs.ravel()
        if water is not None:
            s.h.changeRowsBounds(
                n, s.wi, np.full(n, -INF), np.maximum(water, s.hmin * s.dt * see * 1.0001)
            )  # MWh of hydro left this week
        s.h.changeRowsBounds(len(s.ri), s.ri, rhs, rhs)
        s.h.run()
        assert s.h.getModelStatus() == highspy.HighsModelStatus.kOptimal, s.h.getModelStatus()
        return np.array(s.h.getSolution().col_value[: s.B])


def hydro_cost(w, c):
    n = w.n
    j = np.array([k * w.B + r for k in range(w.K) for r in range(n)], dtype=np.int32)
    w.h.changeColsCost(len(j), j, np.tile(np.asarray(c, float) * w.dt, w.K))


def week(w, net, soc, fore, water=None):
    """One 7-day run. net[T,r] MW. fore: hours of foresight for days 1-6."""
    T = len(net)
    day = round(24 / w.dt)
    out = np.zeros((T, w.B))
    for t in range(T):
        f = fore if t < T - day else fore * (T - t) / day
        see = max(1, min(round(f / w.dt), T - t, w.K))
        x = w.solve(net[t : t + see], soc, see, water)
        out[t] = x
        water = None if water is None else water - x[: w.n] * w.dt
        soc = np.clip(x[5 * w.n : 6 * w.n], 0, w.E)
    return out, soc
