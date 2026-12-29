"""Run every step in order: python run_all.py (about 6 minutes on 4 processor cores)."""

import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"
if __name__ == "__main__":
    for step in ("base", "regions", "check", "table", "validate", "plot", "plot_validation"):
        print(f"== {step}", flush=True)
        subprocess.run([sys.executable, str(SRC / f"{step}.py")], check=True)
