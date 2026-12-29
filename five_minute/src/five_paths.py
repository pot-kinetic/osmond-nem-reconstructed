"""Folders for the 5-minute version, and access to the half-hourly model in the repository's src/."""

import sys
from pathlib import Path

ROOT5 = Path(__file__).resolve().parents[1]
sys.path.insert(1, str(ROOT5.parent / "src"))
DATA5 = ROOT5 / "data" / "nem5.parquet"  # 5-minute input, supplied with the repository
RESULTS5 = ROOT5 / "results"
WORK5 = ROOT5 / "work"  # 5-minute dispatch arrays, not kept in git
WORK5.mkdir(exist_ok=True)
