"""Single-region runs: base case, and three sensitivities (weeks starting half charged, 85% round trip, 16 h foresight throughout)."""

from osmond import *
from multiprocessing import Pool


def f(k):
    t, x = run1(**k)
    return {**k, **summ(t)}, t, x


if __name__ == "__main__":
    r = Pool(4).map(
        f,
        [
            dict(star=1.0, lam=500),
            dict(star=1.0, lam=500, start=0.5),
            dict(star=1.0, lam=500, rte=0.85),
            dict(star=1.0, lam=500, f1=16.0),
        ],
    )
    print(pd.DataFrame([a[0] for a in r]).round(2).T.to_string())
    r[0][1].to_csv(RESULTS / "base_weeks.csv", index=False)
    r[1][1].to_csv(RESULTS / "base_weeks_half.csv", index=False)
    np.save(WORK / "x_base.npy", r[0][2])
    np.save(WORK / "x_half.npy", r[1][2])
    for a in r[:2]:
        t = a[1]
        print(
            "all",
            len(t),
            100 - 100 * t.other.sum() / t.dem.sum(),
            t[t.week > 209].pipe(lambda b: 100 * b.other.sum() / b.dem.sum()),
            t.start.iloc[-1],
        )
