"""Run the 5-minute version: python five_minute/run_all.py (about 2 hours on 4 processor cores)."""

import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"
if __name__ == "__main__":
    for step in ("five_run", "five_compare", "five_plot"):
        print(f"== {step}", flush=True)
        subprocess.run([sys.executable, str(SRC / f"{step}.py")], check=True)
