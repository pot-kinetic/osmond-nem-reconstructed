import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as md
from five_simulate import *

plt.rcParams["font.family"] = "DejaVu Sans"
INK, MUT, B, O, GR = "#1f2328", "#5c6470", "#2a78d6", "#eb6834", "#d9dde2"
r = pd.read_csv(RESULTS5 / "comparison.csv").set_index("case")
C = [
    ("none_uniform", "No links between states"),
    ("today_uniform", "Today's links"),
    ("planned_uniform", "Planned links"),
    ("unlimited_uniform", "Unlimited links"),
    ("today_state", "Today's links, farms sited\nby state demand"),
    ("planned_state", "Planned links, farms sited\nby state demand"),
    ("one_uniform", "Single region"),
]
fig, (a, b) = plt.subplots(
    1,
    2,
    figsize=(13.4, 7.5),
    gridspec_kw=dict(width_ratios=[1, 1.05], wspace=0.13, left=0.165, right=0.98, top=0.79, bottom=0.29),
)
y = np.arange(len(C))[::-1]
for j, (c, l) in enumerate(C):
    v5, v30 = r.loc[c + "_5", "other5"], r.loc[c + "_5", "other30"]
    a.barh(y[j] + 0.2, v5, 0.36, color=B)
    a.barh(y[j] - 0.2, v30, 0.36, color=O)
    a.text(v5 + 0.15, y[j] + 0.2, f"{v5:.2f}", va="center", fontsize=9.5, color=INK)
    a.text(v30 + 0.15, y[j] - 0.2, f"{v30:.2f}", va="center", fontsize=9.5, color=INK)
a.set_yticks(y, [l for _, l in C], fontsize=10.5, color=INK)
a.set_xlim(0, 15.2)
a.set_xlabel("Demand met by other generation (%), 209 weeks", color=MUT)
a.set_title("A. Residual generation by case", loc="left", fontsize=12, color=INK)
t0, t1 = pd.Timestamp("2022-08-10 07:00"), pd.Timestamp("2022-08-10 17:00")
n = (t0 - START).days // 7
i, act, D = series(n, 5)
N = (D.sum(1) - sum(v.sum(1) for v in act.values())) / 1e3
ix = pd.date_range(d.index[i], periods=2016, freq="5min")
k = (ix >= t0) & (ix < t1)
b.axhline(0, color=MUT, lw=0.8)
b.step(ix[k], np.repeat(N.reshape(-1, 6).mean(1), 6)[k], where="post", color=O, lw=2)
b.step(ix[k], N[k], where="post", color=B, lw=1.6)
b.xaxis.set_major_formatter(md.DateFormatter("%H:%M"))
b.set_ylabel("Residual demand (GW)", color=MUT)
b.set_xlabel("NEM time (AEST), 10 August 2022", color=MUT)
b.set_title("B. Example: day of the largest 5-minute change", loc="left", fontsize=12, color=INK)
j = np.flatnonzero(ix == pd.Timestamp("2022-08-10 11:40"))[0]
b.annotate(
    f"+{N[j]-N[j-1]:.1f} GW between\n11:35 and 11:40",
    (ix[j], N[j]),
    (ix[j - 27], N[j] + 4),
    fontsize=9.5,
    color=INK,
    ha="left",
    arrowprops=dict(arrowstyle="-", color=MUT),
)
for q in (a, b):
    q.grid(axis="x" if q is a else "y", color=GR, lw=0.7)
    q.set_axisbelow(True)
    q.tick_params(length=0, colors=MUT if q is b else INK)
    for s in q.spines.values():
        s.set_visible(False)
fig.text(
    0.02, 0.945, "Weekly NEM simulation at 5-minute and 30-minute resolution", fontsize=16, weight="bold", color=INK
)
fig.legend(
    [plt.Rectangle((0, 0), 1, 1, color=c) for c in (B, O)],
    ["5-minute intervals", "30-minute intervals"],
    loc="upper left",
    bbox_to_anchor=(0.013, 0.925),
    ncol=2,
    frameon=False,
    fontsize=11,
)
fig.text(
    0.02,
    0.03,
    "Panel A: bars are the share of demand (including rooftop solar) not met by wind, solar, hydro or storage, 25 August 2021 to 26 August 2025. Farms are scaled uniformly from their actual\n"
    "locations (Osmond's method) unless the label says they are sited by state demand. Five-region cases ration hydro water by state; the single region has no annual water limit.\n"
    "Panel B: residual demand is demand less wind and solar scaled to 60% wind, 20% solar farm and 25% rooftop. Negative values are surplus. Thin blue line: 5-minute; orange line: 30-minute mean.\n"
    "Planned links add EnergyConnect at 650 MW (350 MW today), VNI West and Marinus Link Stage 1 to today's links. Limits in MW are listed in the README.\n"
    "The simulation has 24 GW / 120 GWh of storage and perfect foresight of up to 24 hours. Rooftop solar is a half-hourly AEMO estimate, interpolated to 5 minutes. Not modelled: forecast error,\n"
    "reserves, frequency control, and limits within states. Data: AEMO via nemdata.gencost2050.au. Method after D. Osmond; own reconstruction, not his model.",
    fontsize=8.6,
    color=MUT,
    linespacing=1.45,
    va="bottom",
)
fig.savefig(RESULTS5 / "five-minute-comparison.png", dpi=170)
