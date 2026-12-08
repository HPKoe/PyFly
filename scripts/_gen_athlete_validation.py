"""Generate results/athlete_validation.csv (28 athletes, corrected model).

Usage:
    PYTHONPATH=src python scripts/_gen_athlete_validation.py

Prints summary statistics for the manuscript and writes the CSV with a
``# provenance:`` comment header (read back with ``pd.read_csv(..., comment="#")``).
"""

import subprocess
from pathlib import Path

import pandas as pd

from javelin.analysis.athlete_validation import run_validation


def git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:
        return "unknown"


def main():
    df = run_validation()

    out = Path("results/athlete_validation.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    header = (
        f"# provenance: commit={git_commit()} source=DataCSV/*.csv "
        f"model=corrected-6dof dt=0.002 alpha=gamma-theta "
        f"shell=men_competition"
    )
    with open(out, "w") as f:
        f.write(header + "\n")
        df.to_csv(f, index=False)

    # Summary statistics for the manuscript
    n = len(df)
    n_valid = int(df["valid"].sum())
    delta = df["range_tip"] - df["range_projectile"]
    pct = 100.0 * delta / df["range_projectile"]

    print(f"rows: {n}  valid: {n_valid}")
    print(f"mean v0            : {df['v0'].mean():.2f} m/s")
    print(f"mean theta         : {df['theta_deg'].mean():.2f} deg")
    print(f"mean gamma         : {df['gamma_deg'].mean():.2f} deg")
    print(f"mean alpha (g-th)  : {df['alpha_deg'].mean():.2f} deg "
          f"[{df['alpha_deg'].min():.2f}, {df['alpha_deg'].max():.2f}]")
    print(f"mean range_parab.  : {df['range_projectile'].mean():.2f} m")
    print(f"mean range 6-DOF   : {df['range_tip'].mean():.2f} m")
    print(f"mean delta         : {delta.mean():+.3f} m ({pct.mean():+.2f} %)")
    print(f"max |delta|        : {delta.abs().max():.3f} m")
    print(f"mean alpha_max     : {df['alpha_max_deg'].mean():.2f} deg")
    print(f"written: {out}")


if __name__ == "__main__":
    main()
