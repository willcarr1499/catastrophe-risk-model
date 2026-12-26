"""Rebuild every result in this repository, in order. Takes about five minutes on four processor cores."""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    "storm_model/simulate.py",
    "storm_tracks/1_replay_tracks.py",
    "storm_tracks/2_build_events.py",
    "expected_loss/estimate.py",
    "expected_loss/louisiana.py",
    "bond_portfolio/1_choose_bonds.py",
    "bond_portfolio/2_portfolio.py",
    "bond_portfolio/3_more_checks.py",
    "bond_portfolio/4_steadier.py",
    "backtest/backtest.py",
    "backtest/checks.py",
    "backtest/checks_all_bonds.py",
    "earnings_preview/preview.py",
    "charts/make_charts.py",
]

if __name__ == "__main__":
    for i, step in enumerate(STEPS, 1):
        start = time.time()
        print(f"[{i}/{len(STEPS)}] {step}", flush=True)
        r = subprocess.run([sys.executable, str(ROOT / step)], capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"{step} stopped with an error:\n{r.stderr}")
        print(f"    done in {time.time() - start:.0f} seconds", flush=True)
    print("All results rebuilt. Now run: python -m pytest tests")
