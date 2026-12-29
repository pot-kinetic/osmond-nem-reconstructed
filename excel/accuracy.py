"""Compares the rule with the optimiser when one setting changes at a time. Writes excel/rule_accuracy.json (about 1 minute)."""

import json
from multiprocessing import Pool

from rule import *
import osmond  # noqa: E402  (found through the path set in rule.py)

# label, change for the rule, change for the optimiser, change to the optimiser's targets
CASES = [
    ("Storage energy 60 GWh", dict(E=60), dict(E=60e3), {}),
    ("Storage energy 240 GWh", dict(E=240), dict(E=240e3), {}),
    ("Storage power 12 GW", dict(P=12), dict(P=12e3), {}),
    ("Wind target 50%", dict(wind=0.5), {}, dict(wind=0.5)),
    ("Wind target 70%", dict(wind=0.7), {}, dict(wind=0.7)),
    ("Round-trip efficiency 80%", dict(rte=0.8), dict(rte=0.8), {}),
]


def compare(case):
    label, change, kw, targets = case
    A = simulate(**change)["V"].reshape(NW, 336, 8)
    dem = raw["D"].reshape(NW, 336).sum(1)
    other = A[:, :, 6].sum(1)
    osmond.TGT.update(targets)
    x, _ = run1(star=1.0, lam=500, **kw)
    a = x[x.week <= 209]
    per_year = 52.14 / 209
    return [
        label,
        float(100 * other[:209].sum() / dem[:209].sum()),
        float(100 * a.other.sum() / a.dem.sum()),
        float(A[:209, :, 5].sum() / 2e6 * per_year),
        float(a.hydro.sum() / 1e3 * per_year),
        float(abs(100 * other / dem - 100 * x.other / x.dem).max()),
    ]


if __name__ == "__main__":
    with Pool(4, maxtasksperchild=1) as p:
        r = p.map(compare, CASES, chunksize=1)
    (ROOT / "excel" / "rule_accuracy.json").write_text(json.dumps(r, indent=1))
    print(pd.DataFrame(r).round(2).to_string())
