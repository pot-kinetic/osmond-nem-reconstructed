"""All 5-minute runs, and the half-hourly runs they are compared with, over the same 278 weeks."""

from multiprocessing import Pool
from five_simulate import run

J = [("one", "uniform", 5), ("today", "uniform", 5), ("today", "state", 5), ("unlimited", "uniform", 5)]
J += [
    ("one", "uniform", 5, None, "roofvar", "demand", "_roofvar"),
    ("one", "uniform", 5, None, "rooftop", "sumdem", "_sumdem"),
]
J += [
    ("planned", "uniform", 5),
    ("planned", "state", 5),
    ("none", "uniform", 5),
    ("today", "uniform", 5, None, "roofvar", "demand", "_roofvar"),
]
J += [("one", "uniform", 30)] + [
    (a, b, 30)
    for a, b in (
        ("today", "uniform"),
        ("today", "state"),
        ("unlimited", "uniform"),
        ("planned", "uniform"),
        ("planned", "state"),
        ("none", "uniform"),
    )
]


def f(j):
    run(*j)


if __name__ == "__main__":
    Pool(4).map(f, J, chunksize=1)
