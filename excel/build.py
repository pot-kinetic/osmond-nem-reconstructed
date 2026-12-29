"""Writes excel/osmond-nem-model.xlsx. The formulas do the calculation; rule.py supplies the values stored with them."""

import datetime
import json
import math

import xlsxwriter
from rule import *

OUT = ROOT / "excel" / "osmond-nem-model.xlsx"
m_ = simulate()
S, fac, vre, net, see, J, K, V, end, P, E, hm, hx, eta = (
    m_[k] for k in "S fac vre net see J K V end P E hm hx eta".split()
)
wb = xlsxwriter.Workbook(str(OUT), {"constant_memory": False})
wb.set_calc_mode("auto")
F = lambda **k: wb.add_format({"font_name": "Arial", "font_size": 10, "valign": "vcenter", **k})
t0 = F(bold=True, font_size=14)
h = F(bold=True, text_wrap=True, valign="top", bottom=1)
n0 = F()
wr = F(text_wrap=True, valign="top")
mut = F(font_color="#52514e", text_wrap=True)
mi = F(font_color="#52514e", text_wrap=True, indent=1)
ni = F(indent=1)
hr = F(bold=True, text_wrap=True, valign="top", bottom=1, align="right")
hi = F(bold=True, text_wrap=True, valign="top", bottom=1, indent=1)
b = F(bold=True)
inp = lambda nf: F(font_color="#0000FF", bg_color="#FFFF00", num_format=nf, border=1)
nf = lambda s, **k: F(num_format=s, **k)
dt = nf("d mmm yyyy", align="left")
dth = nf("d mmm yyyy hh:mm")
f1 = nf("0.0")
f2 = nf("0.00")
f0 = nf("#,##0")
gn = nf("0.000", font_color="#008000")
val1 = nf("#,##0.0", font_color="#0000FF")
m = wb.add_worksheet("Model")
wk = wb.add_worksheet("Weeks")
hh = wb.add_worksheet("Half-hours")
ac = wb.add_worksheet("All cases")
no = wb.add_worksheet("Notes")
# settings
m.set_column("A:A", 46, n0)
m.set_column("B:B", 14, n0)
m.set_column("C:C", 17, n0)
m.set_column("D:D", 17, n0)
m.set_column("E:E", 60, n0)
m.write("A1", "Weekly simulation of a mostly renewable National Electricity Market (NEM): Excel version", t0)
m.merge_range(
    "A2:E2",
    "Single region, 30-minute steps, 278 weeks from 25 August 2021. Residual demand is the share of NEM demand not met by wind, solar, hydro or storage. Independent reconstruction of David Osmond's published method; not his code.",
    mut,
)
m.set_row(1, 28)
m.write_row("A4", ["Settings (edit the yellow cells)", "Value", "Osmond's value", "Unit", "Meaning"], h)
[m.write(3, c, x, f) for c, x, f in ((1, "Value", hr), (2, "Osmond's value", hr), (3, "Unit", hi), (4, "Meaning", hi))]
SET = [
    (
        "Wind target",
        "T_wind",
        "wind",
        0.6,
        "0%",
        "share of demand",
        "Yearly output wanted, as a share of the previous 365 days' demand. Output is scaled weekly to reach it.",
    ),
    ("Solar farm target", "T_solar", "solar", 0.2, "0%", "share of demand", "As above."),
    ("Rooftop solar target", "T_rooftop", "roof", 0.25, "0%", "share of demand", "As above."),
    ("Storage power", "Storage_GW", "P", 24, "0.0", "GW", "Highest charge and discharge rate."),
    ("Storage energy", "Storage_GWh", "E", 120, "0", "GWh", "Energy held when full."),
    (
        "Round-trip efficiency",
        "RTE",
        "rte",
        0.9,
        "0%",
        "share",
        "Energy returned per unit of charging. Losses are split equally between charge and discharge.",
    ),
    ("Hydro minimum", "Hydro_min_GW", "hmin", 0.2, "0.0", "GW", "Hydro always generates at least this."),
    ("Hydro maximum", "Hydro_max_GW", "hmax", 6, "0.0", "GW", "No annual water limit applies."),
    (
        "Foresight before June 2025",
        "Foresight_1",
        "f1",
        24,
        "0",
        "hours",
        "Falls to zero over the last day of each week. Use 0.5 to 144.",
    ),
    ("Foresight from June 2025", "Foresight_2", "f2", 16, "0", "hours", "As above."),
    (
        "Starting charge",
        "Start_share",
        "start",
        0.5,
        "0%",
        "share of energy",
        "Assumption; Osmond's value is not published.",
    ),
    (
        "Reset charge every week (1 = yes, 0 = no)",
        "Reset_weekly",
        "reset",
        0,
        "0",
        "",
        "0 carries charge from week to week. Assumption; Osmond's rule is not published.",
    ),
]
for i, (l, nm, k, df, fm, u, mean) in enumerate(SET):
    r = 4 + i
    m.write(r, 0, l, n0)
    m.write(r, 1, S[k], inp(fm))
    if k in ("start", "reset"):
        m.write(r, 2, "not published", F(font_color="#52514e", align="right"))
    else:
        m.write(r, 2, df, nf(fm))
    m.write(r, 3, u, ni)
    m.write(r, 4, mean, mi)
    wb.define_name(nm, f"=Model!$B${r+1}")
dv = lambda c, lo, hi: m.data_validation(
    c,
    {
        "validate": "decimal",
        "criteria": "between",
        "minimum": lo,
        "maximum": hi,
        "error_message": f"Enter a number from {lo} to {hi}.",
    },
)
dv("B5:B7", 0, 3)
dv("B8:B9", 0.001, 10000)
dv("B10", 0.01, 1)
dv("B11:B12", 0, 100)
dv("B13:B14", 0.5, 144)
dv("B15", 0, 1)
m.data_validation("B16", {"validate": "list", "source": [0, 1]})
isdef = "AND(" + ",".join(f"ROUND(B{5+i}-{x[3]},9)=0" for i, x in enumerate(SET)) + ")"
isd = all(abs(S[x[2]] - x[3]) < 1e-9 for x in SET)
m.write_formula(
    "A17",
    f'=IF({isdef},"Settings are at their original values: the comparison columns below apply.","Settings have been changed: columns C and D below still show results for the original settings.")',
    b,
    (
        "Settings are at their original values: the comparison columns below apply."
        if isd
        else "Settings have been changed: columns C and D below still show results for the original settings."
    ),
)
m.write_row("G4", ["Derived", "Value"], h)
m.set_column("F:F", 3)
m.set_column("G:G", 26, n0)
m.set_column("H:H", 12, n0)
for i, (l, nm, f, v) in enumerate(
    [
        ("One-way efficiency", "Eta", "=SQRT(RTE)", eta),
        ("Storage power, MW", "P_MW", "=Storage_GW*1000", P),
        ("Storage energy, MWh", "E_MWh", "=Storage_GWh*1000", E),
        ("Hydro minimum, MW", "H_low", "=Hydro_min_GW*1000", hm),
        ("Hydro maximum, MW", "H_high", "=Hydro_max_GW*1000", hx),
    ]
):
    m.write(4 + i, 6, l, n0)
    m.write_formula(4 + i, 7, f, nf("#,##0.000" if i == 0 else "#,##0"), v)
    wb.define_name(nm, f"=Model!$H${5+i}")
# half-hours
R0 = 5  # Excel row of the zero line
hh.write("A1", "Half-hourly dispatch (NEM time, UTC+10). Blue: recorded data. Black: formulas.", b)
hh.write_row("A2", ["MW unless stated"])
H = [
    "Time",
    "Week",
    "Demand incl. rooftop",
    "Wind, recorded",
    "Solar farm, recorded",
    "Rooftop solar, recorded",
    "Scaled wind and solar",
    "Net demand",
    "Steps visible",
    "Cumulative storage change, hydro at minimum, MWh",
    "Cumulative storage change, hydro at maximum, MWh",
    "Charge at start, MWh",
    "Planned other",
    "Planned hydro",
    "Discharge",
    "Charge",
    "Hydro",
    "Other (residual demand)",
    "Curtailment",
    "Charge at end, MWh",
]
hh.write_row(3, 0, H, h)
hh.set_row(3, 66)
hh.set_column("A:A", 17, dth)
hh.set_column("B:B", 6)
hh.set_column("C:T", 12, n0)
hh.freeze_panes(5, 1)
hh.write(4, 0, "Starting values", n0)
hh.write(4, 9, 0, f1)
hh.write(4, 10, 0, f1)
hh.write_formula(4, 19, "=Start_share*E_MWh", f1, S["start"] * E)
for t in range(T):
    r = 6 + t
    z = r - 1
    n = see[t]
    wkn = t // 336 + 1
    hh.write_datetime(z, 0, idx[t].to_pydatetime(), dth)
    hh.write_number(z, 1, wkn, n0)
    for c, k in enumerate("DWSR"):
        hh.write_number(z, 2 + c, raw[k][t], val1)
    w = wkn + 4
    kr = f"K{r}:INDEX(K:K,{r-1}+I{r})"
    jr = f"J{r}:INDEX(J:J,{r-1}+I{r})"
    lf = 336 - t % 336
    fs = "Foresight_1" if idx[t] < pd.Timestamp("2025-06-01") else "Foresight_2"
    fx = [
        f"=D{r}*Weeks!$G${w}+E{r}*Weeks!$H${w}+F{r}*Weeks!$I${w}",
        f"=C{r}-G{r}",
        f"=MAX(1,MIN(ROUND({fs}*2,0),{lf}))" if lf > 48 else f"=MAX(1,MIN(ROUND({fs}*{lf}/24,0),{lf}))",
        f"=J{r-1}+IF(H{r}<H_low,MIN(H_low-H{r},P_MW)*Eta,-MIN(H{r}-H_low,P_MW)/Eta)*0.5",
        f"=K{r-1}+IF(H{r}<H_high,MIN(H_high-H{r},P_MW)*Eta,-MIN(H{r}-H_high,P_MW)/Eta)*0.5",
        f"=IF(Reset_weekly=1,Start_share*E_MWh,T{r-1})" if t % 336 == 0 else f"=T{r-1}",
        f"=IF(L{r}+MIN({kr})-K{r-1}>=-0.001,0,SUMPRODUCT(MAX((K{r-1}-L{r}-{kr})/(ROW({kr})-{r-1})))*Eta*2)",
        f"=IF(AND(M{r}=0,L{r}+MAX({jr})-J{r-1}>=E_MWh-0.001),H_low,H_high)",
        f"=MAX(0,MIN(H{r}-N{r}-M{r},P_MW,L{r}*Eta*2))",
        f"=MAX(0,MIN(N{r}+M{r}-H{r},P_MW,(E_MWh-L{r})/Eta*2))",
        f"=N{r}-MIN(N{r}-H_low,MAX(0,N{r}-H{r}-P{r}))",
        f"=MAX(0,M{r}+MAX(0,H{r}-N{r}-M{r}-O{r})-MAX(0,N{r}+M{r}-H{r}-P{r}))",
        f"=MAX(0,H_low-H{r}-P{r})",
        f"=MIN(E_MWh,MAX(0,L{r}+P{r}*Eta*0.5-O{r}/Eta*0.5))",
    ]
    vals = [
        vre[t],
        net[t],
        n,
        J[t],
        K[t],
        V[t, 0],
        V[t, 1],
        V[t, 2],
        V[t, 3],
        V[t, 4],
        V[t, 5],
        V[t, 6],
        V[t, 7],
        end[t],
    ]
    for c, (f, v) in enumerate(zip(fx, vals)):
        hh.write_formula(z, 6 + c, f, f0 if c != 2 else n0, float(v))
# weeks
base = pd.read_csv(ROOT / "r/results/base_weeks.csv")
pub = pd.read_csv(ROOT / "data/osmond_weekly_results.csv").drop_duplicates("week").set_index("week").renewable_pct
wk.write("A1", "Weekly results. Blue: data. Black: formulas.", b)
WH = [
    "Week",
    "Start",
    "Previous 365 days: demand, TWh",
    "Wind, TWh",
    "Solar farm, TWh",
    "Rooftop solar, TWh",
    "Scale factor, wind",
    "Scale factor, solar farm",
    "Scale factor, rooftop",
    "Demand, GWh",
    "Scaled wind and solar, GWh",
    "Hydro, GWh",
    "Other, GWh",
    "Curtailment, GWh",
    "Net storage discharge, GWh",
    "Residual demand, % (this workbook)",
    "Residual demand, % (optimiser, original settings)",
    "Residual demand, % (published by Osmond)",
    "Peak other, GW",
    "Balance error, GWh",
]
wk.write_row(3, 0, WH, h)
wk.set_row(3, 66)
wk.set_column("A:A", 7, n0)
wk.set_column("B:B", 13, dt)
wk.set_column("C:T", 13, n0)
wk.freeze_panes(4, 2)
A = V.reshape(NW, 336, 8)
D_ = raw["D"].reshape(NW, 336).sum(1) / 2e3
VR = vre.reshape(NW, 336).sum(1) / 2e3
hy, ot, cu = [A[:, :, c].sum(1) / 2e3 for c in (5, 6, 7)]
nd = (A[:, :, 3] - A[:, :, 4]).sum(1) / 2e3
pk = A[:, :, 6].max(1) / 1e3
res = 100 * ot / D_
blue3 = nf("0.000", font_color="#0000FF")
blue2 = nf("0.00", font_color="#0000FF")
for w in range(NW):
    r = 5 + w
    a = 6 + 336 * w
    e = a + 335
    q = lambda c: f"SUM('Half-hours'!{c}{a}:{c}{e})/2000"
    wk.write_number(r - 1, 0, w + 1, n0)
    wk.write_datetime(r - 1, 1, idx[336 * w].to_pydatetime(), dt)
    for c in range(4):
        wk.write_number(r - 1, 2 + c, py[c, w], blue3)
    for c, nm in enumerate(("T_wind", "T_solar", "T_rooftop")):
        wk.write_formula(r - 1, 6 + c, f'={nm}*$C{r}/{"DEF"[c]}{r}', nf("0.000"), fac[c, w])
    for c, (f, v) in enumerate(
        [(q("C"), D_), (q("G"), VR), (q("Q"), hy), (q("R"), ot), (q("S"), cu), (q("O") + "-" + q("P"), nd)]
    ):
        wk.write_formula(r - 1, 9 + c, "=" + f, nf("#,##0.0"), float(v[w]))
    wk.write_formula(r - 1, 15, f"=100*M{r}/J{r}", f2, res[w])
    wk.write_number(r - 1, 16, round(100 * base.other[w] / base.dem[w], 3), blue2)
    if w + 1 in pub.index:
        wk.write_number(r - 1, 17, round(100 - pub[w + 1], 2), blue2)
    wk.write_formula(r - 1, 18, f"=MAX('Half-hours'!R{a}:R{e})/1000", f2, pk[w])
    wk.write_formula(
        r - 1, 19, f"=K{r}+L{r}+M{r}-N{r}+O{r}-J{r}", nf("0.000000"), VR[w] + hy[w] + ot[w] - cu[w] + nd[w] - D_[w]
    )
last = 4 + NW
# results
opt = pd.read_csv(ROOT / "r/results/summary.csv").set_index("case").loc["base_weeks"]
yrs = lambda b: [100 * b.other[52 * y : 52 * y + 52].sum() / b.dem[52 * y : 52 * y + 52].sum() for y in range(4)]
oy = yrs(base)
B = pd.DataFrame(dict(other=ot, dem=D_))
my = yrs(B)
rg = lambda c, x, y: f"Weeks!{c}{4+x}:{c}{4+y}"
rat = lambda n, dn, x, y: f"=100*SUM({rg(n,x,y)})/SUM({rg(dn,x,y)})"
m.write_row("A19", ["Results", "This workbook", "Optimiser (R, Python)", "Published by Osmond", "Period and notes"], h)
[
    m.write(18, c, x, f)
    for c, x, f in (
        (1, "This workbook", hr),
        (2, "Optimiser (R, Python)", hr),
        (3, "Published by Osmond", hr),
        (4, "Period and notes", hi),
    )
]
m.set_row(18, 28)
sc = slice(0, 209)
ab = np.abs(res - 100 * base.other / base.dem)
RS = [
    (
        "Residual demand, % of demand",
        rat("M", "J", 1, 209),
        100 * ot[sc].sum() / D_[sc].sum(),
        opt.other,
        1.5,
        "209 weeks, 25 August 2021 to 26 August 2025",
    )
]
for y, p in enumerate((1.2, 1.1, 2.4, 1.4)):
    RS.append(
        (f"  Year {y+1}", rat("M", "J", 52 * y + 1, 52 * y + 52), my[y], oy[y], p, f"Weeks {52*y+1} to {52*y+52}")
    )
RS += [
    (
        "Residual demand, latest 52 weeks, %",
        rat("M", "J", 227, 278),
        100 * ot[226:].sum() / D_[226:].sum(),
        opt.last52,
        None,
        "24 December 2025 to 22 December 2026",
    ),
    (
        "Highest week, %",
        f'=MAX({rg("P",1,209)})',
        res[sc].max(),
        opt.worst,
        18.6,
        "209 weeks. The published value is for the week of 12 June 2024",
    ),
    (
        "Peak other, GW",
        f'=MAX({rg("S",1,209)})',
        pk[sc].max(),
        opt.peak,
        10.2,
        "209 weeks. Least reliable output: depends on the charge carry-over rule",
    ),
    (
        "Curtailment, % of scaled wind and solar",
        rat("N", "K", 1, 209),
        100 * cu[sc].sum() / VR[sc].sum(),
        opt.curt,
        16,
        '209 weeks. Published as "about 16%"',
    ),
    (
        "Hydro, TWh per year",
        f'=SUM({rg("L",1,209)})/1000/209*52.14',
        hy[sc].sum() / 1e3 / 209 * 52.14,
        opt.hyd,
        15,
        '209 weeks. Published as "about 15 TWh"',
    ),
    (
        "Mean absolute weekly difference from optimiser, points",
        "=SUMPRODUCT(ABS(Weeks!P5:P282-Weeks!Q5:Q282))/278",
        ab.mean(),
        None,
        None,
        "278 weeks, percentage points. Applies to the original settings only",
    ),
    (
        "Largest weekly difference from optimiser, points",
        "=SUMPRODUCT(MAX(ABS(Weeks!P5:P282-Weeks!Q5:Q282)))",
        ab.max(),
        None,
        None,
        "As above",
    ),
    (
        "Largest weekly energy balance error, GWh",
        "=SUMPRODUCT(MAX(ABS(Weeks!T5:T282)))",
        0,
        None,
        None,
        "Should be zero",
    ),
]
for i, (l, f, v, o1, p, nt) in enumerate(RS):
    r = 19 + i
    bd = i == 0
    ff = "0.00" if i < len(RS) - 1 else "0.000000"
    m.write(r, 0, l, b if bd else n0)
    m.write_formula(r, 1, f, nf(ff, bold=bd), float(v))
    if o1 is not None:
        m.write_number(r, 2, round(float(o1), 2), nf("0.00"))
    if p is not None:
        m.write_number(r, 3, p, nf("0.0"))
    m.write(r, 4, nt, mi)
e = 20 + len(RS)
m.merge_range(
    e,
    0,
    e,
    4,
    'Published figures: RenewEconomy, 29 January 2026. "Other" is plant such as gas that supplies the residual demand. It is not unserved demand.',
    mut,
)
m.set_row(e, 28)
ch = wb.add_chart({"type": "line"})
ln = dict(categories=f"=Weeks!$B$5:$B${last}")
ch.add_series(
    {
        **ln,
        "name": "This workbook (formulas), every week",
        "values": f"=Weeks!$P$5:$P${last}",
        "line": {"color": "#2a78d6", "width": 1.75},
    }
)
ch.add_series(
    {
        **ln,
        "name": "Optimiser (R, Python), original settings, every week",
        "values": f"=Weeks!$Q$5:$Q${last}",
        "line": {"color": "#1f1f1d", "width": 1, "dash_type": "round_dot"},
    }
)
ch.add_series(
    {
        **ln,
        "name": "Published by Osmond (173 weeks could be read)",
        "values": f"=Weeks!$R$5:$R${last}",
        "line": {"none": True},
        "marker": {"type": "circle", "size": 4, "fill": {"color": "#eb6834"}, "border": {"color": "#eb6834"}},
    }
)
fo = lambda s, **k: {"name": "Arial", "size": s, "color": "#1f1f1d", **k}
ch.set_title({"name": "Weekly residual demand, single region, % of NEM demand", "name_font": fo(12), "overlay": False})
ch.show_blanks_as("gap")
ch.set_x_axis(
    {
        "date_axis": True,
        "num_format": "mmm yyyy",
        "major_unit": 6,
        "major_unit_type": "months",
        "num_font": fo(9),
        "name": "Week starting",
        "name_font": fo(9, bold=False),
    }
)
ch.set_y_axis(
    {
        "name": "% of demand",
        "name_font": fo(9, bold=False),
        "num_font": fo(9),
        "num_format": "0",
        "min": 0,
        "major_gridlines": {"visible": True, "line": {"color": "#ecebe7"}},
    }
)
ch.set_legend({"position": "bottom", "font": fo(9)})
ch.set_size({"width": 1120, "height": 400})
m.insert_chart(e + 2, 0, ch)
[m.set_row(q, 27) for q in (4, 9, 15)]
# all cases
ac.write(
    "A1",
    "Results of all 18 optimiser cases (R version). Values, not formulas: the five-region cases need an optimiser and cannot be calculated here.",
    b,
)
cs = pd.read_csv(ROOT / "r/results/summary.csv")
L = {
    "today": "Present link limits (EnergyConnect 350 MW)",
    "pec150": "EnergyConnect at 150 MW",
    "pec650": "EnergyConnect complete (650 MW)",
    "planned": "EnergyConnect complete, VNI West and Marinus Stage 1",
    "highflow": "Each link at its highest flow, 1 October to 28 December 2026",
    "unlimited": "Unlimited transfer",
    "none": "No transfer",
}


def lab(c):
    q = {
        "base_weeks": "Single region",
        "base_weeks_half": "Single region, every week starts half charged",
        "base_rte85": "Single region, 85% round-trip efficiency",
        "base_foresight16": "Single region, 16 hours foresight throughout",
    }
    if c in q:
        return q[c], "Osmond", "Not limited"
    _, l, s, w = c.split("_")
    return (
        "Five regions: " + L[l],
        {"uniform": "Osmond", "state": "By state demand"}[s],
        {"water": "Limited", "free": "Not limited"}[w],
    )


ac.write_row(
    3,
    0,
    [
        "Case",
        "Siting of wind and solar farms",
        "Hydro water",
        "Residual demand, %, 209 weeks",
        "Lowest year, %",
        "Highest year, %",
        "Latest 52 weeks, %",
        "Highest week, %",
        "Highest week, start",
        "Peak other, GW",
        "Curtailment, %",
        "Hydro, TWh per year",
        "NSW, % of state demand",
        "QLD, %",
        "VIC, %",
        "SA, %",
        "TAS, %",
    ],
    h,
)
for i, x in cs.iterrows():
    ac.write_row(4 + i, 0, lab(x.case), n0)
    for j, c in enumerate(
        [
            "other",
            "ymin",
            "ymax",
            "last52",
            "worst",
            "worst_wk",
            "peak",
            "curt",
            "hyd",
            "nsw",
            "qld",
            "vic",
            "sa",
            "tas",
        ]
    ):
        v = x[c]
        if c == "worst_wk":
            ac.write_datetime(4 + i, 3 + j, pd.Timestamp(v).to_pydatetime(), dt)
        elif v == v:
            ac.write_number(4 + i, 3 + j, abs(round(v, 4)), f1)
ac.set_column("A:A", 66, n0)
ac.set_column("B:C", 18, n0)
ac.set_column("D:Q", 12, n0)
ac.set_row(3, 54)
ac.freeze_panes(4, 1)
ac.write(
    24,
    0,
    'Siting "Osmond": every state\'s output is scaled by one factor. "By state demand": the same NEM wind and solar farm energy, placed in proportion to state demand.',
    mut,
)
ac.set_row(24, 42)
# notes
no.set_column("A:A", 46, wr)
no.set_column("B:E", 22, wr)
no.write("A1", "Method, limits and sources", t0)
sens = json.load(open(ROOT / "excel/rule_accuracy.json"))
NT = [
    (
        "Difference from the R and Python versions",
        "Those versions solve an optimisation for every half-hour. Excel cannot do that for 93,408 steps, so this workbook uses a fixed rule with the same foresight, storage and hydro limits.",
    ),
    (
        "Dispatch rule",
        "Column references are to the Half-hours sheet.\n1. If storage would run out inside the visible hours even with hydro at maximum, other plant starts early at a constant rate that just avoids it (M).\n2. Hydro runs at minimum if storage will fill inside the visible hours without more hydro; otherwise at maximum (N).\n3. Storage takes any surplus and meets any deficit, within its power and energy limits (O, P).\n4. Other plant meets what is left (R). Surplus first reduces other plant, then hydro, then wind and solar (Q, R, S).",
    ),
    (
        "Scaling",
        "Each week, recorded output is multiplied by: target x previous 365 days' demand / previous 365 days' output.",
    ),
    ("Demand", "Generation less charging and pumping, plus net imports, plus rooftop solar."),
    (
        "Not modelled",
        "Limits between and inside states, link losses, outages, demand growth, annual hydro water, forecast error and cost. Recorded wind and solar output is after actual curtailment.",
    ),
    (
        "Recalculation",
        "About 1.3 million formulas. Recalculation after a change took about 4 seconds in LibreOffice; it has not been timed in Excel. To make several changes, set Formulas > Calculation Options > Manual, then press F9.",
    ),
    ("Colours", "Yellow with blue text: settings to edit. Blue: data or stored results. Black: formulas."),
    (
        "Sources",
        "Australian Energy Market Operator (AEMO), NEMWEB, © AEMO, used under AEMO's copyright permission, via NEM 2050 explorer (nemdata.gencost2050.au, CC BY 4.0), averaged to half-hours with short gaps interpolated. Published results: D. Osmond weekly posts and RenewEconomy, 29 January 2026. Not reviewed or endorsed by AEMO or Osmond.",
    ),
    ("Code", "github.com/pot-kinetic/osmond-nem-reconstructed"),
]
r = 2
for a_, x in NT:
    no.write(r, 0, a_, F(bold=True, valign="top"))
    no.merge_range(r, 1, r, 4, x, wr)
    no.set_row(r, 14 * sum(max(1, math.ceil(len(p) / 88)) for p in x.split("\n")) + 4)
    r += 1
if sens:
    r += 1
    no.merge_range(r, 0, r, 4, "Accuracy of the rule when settings change: 209 weeks unless stated (stored results)", b)
    r += 1
    no.write_row(
        r,
        0,
        [
            "Setting changed (one at a time)",
            "Residual demand, this workbook, %",
            "Residual demand, optimiser, %",
            "Largest weekly difference, points, 278 weeks",
            "Hydro, workbook / optimiser, TWh per year",
        ],
        h,
    )
    r += 1
    for q in sens:
        no.write(r, 0, q[0], wr)
        [no.write_number(r, 1 + j, q[c], f2) for j, c in enumerate((1, 2, 5))]
        no.write(r, 4, f"{q[3]:.1f} / {q[4]:.1f}", F(align="right"))
        r += 1
for s_ in (m, wk, hh, ac, no):
    s_.hide_gridlines(2)
m.set_landscape()
m.fit_to_pages(1, 1)
m.activate()
wb.set_properties({"title": "Weekly NEM simulation, Excel version"})
wb.close()
print(
    "residual demand %.3f hyd %.2f peak %.2f curt %.2f mae %.3f max %.2f"
    % (
        100 * ot[sc].sum() / D_[sc].sum(),
        hy[sc].sum() / 1e3 / 209 * 52.14,
        pk[sc].max(),
        100 * cu[sc].sum() / VR[sc].sum(),
        ab.mean(),
        ab.max(),
    )
)
