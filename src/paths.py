"""Folder locations, all relative to the repository root."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "nem30.parquet"  # half-hourly input, supplied with the repository
RAW = ROOT / "raw"  # yearly source files, only needed to rebuild the input
RESULTS = ROOT / "results"  # weekly and summary tables, chart
WORK = ROOT / "work"  # half-hourly dispatch arrays, not kept in git
for _p in (RAW, RESULTS, WORK):
    _p.mkdir(exist_ok=True)
