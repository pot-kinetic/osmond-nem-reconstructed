"""Draw results/weekly-validation.png."""

from style import FONT, shrink
from paths import RESULTS
import pandas as pd
import matplotlib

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
        "ytick.color": "#52514e",
    }
)
B, INK, MU = "#2a78d6", "#1f1f1d", "#52514e"
m = pd.read_csv(RESULTS / "weekly_comparison.csv", parse_dates=["week_start"])
m["start"] = m.week_start
m["osmond"] = m.renewable_pct
m["ours"] = m.model_pct
m["diff"] = m.difference
m["p"] = 100 - m.osmond
m["r"] = 100 - m.ours
b = pd.read_csv(RESULTS / "base_weeks.csv", parse_dates=["start"])
b["r"] = 100 * b.other / b.dem
fig = plt.figure(figsize=(14, 9.8), dpi=160, facecolor="white")
fig.text(
    0.05, 0.955, "Weekly residual demand: Osmond's published results and the reconstruction", fontsize=18, weight="bold"
)
fig.text(
    0.05,
    0.923,
    "Residual demand: share of NEM demand not met by wind, solar, hydro or storage. Single-region model, 24 GW / 120 GWh storage. Weeks starting Aug 2021 to Dec 2026.",
    fontsize=11.5,
    color=MU,
)
a = fig.add_axes([0.06, 0.555, 0.91, 0.31])
a.set_title(f"A. By week ({len(m)} published weeks)", loc="left", fontsize=13, weight="bold", pad=10)
a.plot(b.start, b.r, color=B, lw=1.4, zorder=2)
a.plot(m.start, m.p, "o", ms=6, mfc="white", mec=INK, mew=1.3, zorder=3, clip_on=False)
a.set_ylim(0, 20.5)
a.set_xlim(b.start.min() - pd.Timedelta(days=20), b.start.max() + pd.Timedelta(days=20))
a.set_ylabel("% of demand")
a.grid(axis="y", color="#ecebe7")
a.set_axisbelow(True)
a.axvspan(b.start.min(), pd.Timestamp("2023-08-16"), color="#f4f3ef", zorder=0)
a.text(
    pd.Timestamp("2021-09-10"),
    19,
    "Shaded: only 5 published weekly\nresults could be read",
    va="top",
    fontsize=11,
    color=MU,
)
s = fig.add_axes([0.075, 0.105, 0.31, 0.345])
s.set_title("B. Published against reconstructed", loc="left", fontsize=13, weight="bold", pad=10)
s.plot([0, 20], [0, 20], color="#9b9a94", lw=1.2)
s.fill_between([0, 20], [-2, 18], [2, 22], color="#ecebe7", zorder=0)
s.plot(m.p, m.r, "o", ms=7, color=B, mec="white", mew=0.8, clip_on=False)
s.set_xlim(0, 20.5)
s.set_ylim(0, 20.5)
s.set_xlabel("Published, % of demand")
s.set_ylabel("Reconstructed, % of demand")
k = fig.add_axes([0.44, 0.085, 0.54, 0.39])
k.axis("off")
k.set_xlim(0, 1)
k.set_ylim(0, 1)
k.plot(0.012, 0.95, "o", ms=6, mfc="white", mec=INK, mew=1.3)
k.text(0.045, 0.95, "Panel A: published by Osmond (one marker per week)", va="center", fontsize=11)
k.plot([0, 0.025], [0.87, 0.87], color=B, lw=1.8)
k.text(0.045, 0.87, "Panel A: reconstruction, all 278 weeks", va="center", fontsize=11)
k.plot(0.012, 0.79, "o", ms=7, color=B, mec="white")
k.text(
    0.045,
    0.79,
    f"Panel B: one marker per published week ({int(((m.p<.05)&(m.r<.05)).sum())} weeks lie at or next to zero)",
    va="center",
    fontsize=11,
)
k.plot([0, 0.025], [0.71, 0.71], color="#9b9a94", lw=1.2)
k.text(0.045, 0.71, "Panel B: line of equal values. Grey band: within 2 percentage points", va="center", fontsize=11)
g = [
    (
        "Published residual demand",
        "Weeks",
        "Mean absolute\ndifference",
        "Mean difference\n(ours less his)",
        "Largest\ndifference",
    )
]
for n, q in (
    ("None (100% renewable)", m[m.osmond >= 99.95]),
    ("Up to 5%", m[(m.osmond < 99.95) & (m.osmond >= 95)]),
    ("Above 5%", m[m.osmond < 95]),
    ("All weeks", m),
):
    d = -q["diff"]
    g.append(
        (
            n,
            len(q),
            f"{d.abs().mean():.1f}",
            f"{round(d.mean(),1)+0:+.1f}".replace("-", "−") if abs(d.mean()) >= 0.05 else "0.0",
            f"{d.abs().max():.1f}",
        )
    )
for i, r in enumerate(g):
    y = 0.56 - (0 if i == 0 else 0.035 + i * 0.075)
    for x, v, h in zip((0, 0.40, 0.57, 0.79, 0.98), r, ("left", "right", "right", "right", "right")):
        k.text(
            x,
            y,
            v,
            ha=h,
            va="center",
            fontsize=11,
            weight="bold" if i in (0, 4) else "normal",
            color=MU if i == 0 else INK,
        )
k.plot([0, 0.98], [0.495, 0.495], color="#b9b8b3", lw=1)
k.text(0, 0.155, "Differences in percentage points of demand", fontsize=10.5, color=MU, va="center")
k.text(
    0,
    0.105,
    "Sources: D. Osmond weekly posts (Bluesky, X, copies on Mastodon and Thread Reader) and RenewEconomy,\n29 Jan 2026. Reconstruction data: AEMO NEMWEB via NEM 2050 explorer (CC BY 4.0). Every weekly figure\nthat could be read is included, except one post that repeats the previous week. Model unchanged for this test.",
    fontsize=10,
    color=MU,
    va="top",
    linespacing=1.5,
)
shrink(fig)
fig.savefig(RESULTS / "weekly-validation.png")
