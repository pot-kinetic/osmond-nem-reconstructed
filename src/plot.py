"""Draw results/osmond-state-limits.png."""

import pandas as pd
import matplotlib
from paths import RESULTS
from style import FONT, shrink

matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update(
    {
        "font.family": FONT,
        "font.size": 12,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#b9b8b3",
        "text.color": "#1f1f1d",
        "axes.labelcolor": "#52514e",
        "xtick.color": "#52514e",
        "ytick.color": "#1f1f1d",
    }
)
B, O, INK, MU = "#2a78d6", "#eb6834", "#1f1f1d", "#52514e"
s = pd.read_csv(RESULTS / "summary.csv").set_index("case")
b = pd.read_csv(RESULTS / "base_weeks.csv")
yr = lambda y: (lambda a: 100 * a.other.sum() / a.dem.sum())(b[(b.week > 52 * y) & (b.week <= 52 * (y + 1))])
wk = lambda w: (lambda a: 100 * a.other / a.dem)(b[b.week == w].iloc[0])
A = (
    [("Mean, 209 weeks", 1.5, s.other["base_weeks"])]
    + [(f"Year {i+1}", p, yr(i)) for i, p in enumerate((1.2, 1.1, 2.4, 1.4))]
    + [
        (f"Week of {n}", p, wk(w))
        for w, n, p in (
            (97, "28 Jun 2023", 10.7),
            (144, "22 May 2024", 17.5),
            (147, "12 Jun 2024", 18.6),
            (148, "19 Jun 2024", 15.1),
            (195, "14 May 2025", 10.6),
        )
    ]
)
fig = plt.figure(figsize=(14, 10.6), dpi=160, facecolor="white")
L = 0.04
fig.text(
    L,
    0.955,
    "Residual demand in a reconstruction of Osmond's NEM simulation, with and without interconnector limits",
    fontsize=17.5,
    weight="bold",
)
fig.text(
    L,
    0.922,
    'Residual demand: demand not met by wind, solar, hydro or storage, met by "other" plant such as gas. Actual half-hourly NEM data, 25 Aug 2021 to 26 Aug 2025.',
    fontsize=12,
    color=MU,
)
a = fig.add_axes([0.145, 0.285, 0.27, 0.55])
a.set_title(
    "A. Single-region model: published and reconstructed", loc="left", fontsize=13, weight="bold", x=-0.39, pad=14
)
for i, (n, p, q) in enumerate(A):
    a.plot([p, q], [i, i], color="#c9c8c2", lw=2, zorder=1)
    a.plot(p, i, "o", ms=11, mfc="white", mec=INK, mew=1.8, zorder=2)
    a.plot(q, i, "o", ms=8, color=B, zorder=3)
    a.text(max(p, q) + 0.75, i, f"{p:.1f} | {q:.1f}", va="center", fontsize=11)
a.set_yticks(range(len(A)), [x[0] for x in A])
a.invert_yaxis()
a.set_xlim(0, 24)
a.set_xlabel("Residual demand, % of demand")
a.grid(axis="x", color="#ecebe7")
a.set_axisbelow(True)
a.tick_params(length=0)
c = fig.add_axes([0.665, 0.285, 0.29, 0.55])
c.set_title(
    "B. Five-region model: effect of transfer limits and siting",
    loc="left",
    fontsize=13,
    weight="bold",
    x=-0.655,
    pad=14,
)
C = [
    ("Single region (panel A)", "base_weeks"),
    ("Five regions, unlimited transfer,\nhydro water held by state", "r_unlimited_uniform_water.csv"),
    ("Today's limits, Osmond's siting", "r_today_uniform_water.csv"),
    ("EnergyConnect complete,\nOsmond's siting", "r_pec650_uniform_water.csv"),
    ("Also VNI West and Marinus Stage 1,\nOsmond's siting", "r_planned_uniform_water.csv"),
    ("No transfer, Osmond's siting", "r_none_uniform_water.csv"),
    ("Today's limits, state-matched siting", "r_today_state_water.csv"),
    ("EnergyConnect complete,\nstate-matched siting", "r_pec650_state_water.csv"),
    ("Also VNI West and Marinus Stage 1,\nstate-matched siting", "r_planned_state_water.csv"),
]
for i, (n, k) in enumerate(C):
    r = s.loc[k]
    c.barh(i, r.other, height=0.52, color=O if "state-matched" in n else B)
    c.plot([r.ymin, r.ymax], [i, i], color=INK, lw=1.4)
    for v in (r.ymin, r.ymax):
        c.plot([v, v], [i - 0.11, i + 0.11], color=INK, lw=1.4)
    c.plot(r.last52, i + 0.36, "D", ms=6, mfc="white", mec=INK, mew=1.4, zorder=4)
    c.text(r.ymax + 0.35, i, f"{r.other:.1f}%", va="center", fontsize=12, weight="bold")
c.set_yticks(range(len(C)), [x[0] for x in C])
c.invert_yaxis()
c.set_xlim(0, 18)
c.set_xlabel("Residual demand, % of demand")
c.grid(axis="x", color="#ecebe7")
c.set_axisbelow(True)
c.tick_params(length=0)
k = fig.add_axes([0, 0.035, 1, 0.195])
k.axis("off")
k.set_xlim(0, 1)
k.set_ylim(0, 1)
k.plot(0.047, 0.86, "o", ms=11, mfc="white", mec=INK, mew=1.8)
k.text(0.06, 0.86, "Published by Osmond (RenewEconomy, 29 Jan 2026)", va="center", fontsize=11)
k.plot(0.047, 0.68, "o", ms=8, color=B)
k.text(
    0.06, 0.68, "Reconstruction. Grey line: difference. Numbers: published | reconstructed", va="center", fontsize=11
)
for y, col, t in (
    (0.86, B, "Osmond's siting: existing wind and solar in every state multiplied by the same factor"),
    (0.68, O, "State-matched: same NEM wind and solar energy, sited by state demand"),
):
    k.add_patch(plt.Rectangle((0.5, y - 0.05), 0.018, 0.1, color=col))
    k.text(0.526, y, t, va="center", fontsize=11)
k.plot(0.047, 0.5, "D", ms=6, mfc="white", mec=INK, mew=1.4)
k.text(0.06, 0.5, "Panel B: mean of the latest 52 weeks, 24 Dec 2025 to 22 Dec 2026", va="center", fontsize=11)
k.plot([0.5, 0.518], [0.5, 0.5], color=INK, lw=1.4)
[k.plot([v, v], [0.46, 0.54], color=INK, lw=1.4) for v in (0.5, 0.518)]
k.text(
    0.526,
    0.5,
    "Bar and number: mean of 209 weeks. Range bar: lowest to highest 52-week year",
    va="center",
    fontsize=11,
)
k.text(
    0.04,
    0.33,
    "Inputs (Osmond): wind 60%, solar farms 20%, rooftop solar 25% of the previous year's demand; storage 24 GW / 120 GWh, 90% round trip; hydro 0.2 to 6 GW; foresight 24 h, 16 h from June 2025.\n"
    "Our assumptions: optimised dispatch, storage split by state demand, hydro stores refilled at 15 TWh/yr in total. Not modelled: limits inside states, outages, demand growth, cost.\n"
    "Today's limits (typical MW, forward/reverse): NSW-QLD 1,000/1,600; VIC-NSW 1,000/400; SA-VIC 850/870; NSW-SA (EnergyConnect) 350/350, or 650/650 when complete; TAS-VIC 594/478.\nData: AEMO NEMWEB via NEM 2050 explorer (CC BY 4.0).",
    va="top",
    fontsize=10,
    color=MU,
    linespacing=1.55,
)
shrink(fig)
fig.savefig(RESULTS / "osmond-state-limits.png")
