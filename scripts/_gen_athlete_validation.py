"""Generate results/athlete_validation.csv (28 throws).

Usage:
    PYTHONPATH=src python scripts/_gen_athlete_validation.py

Prints summary statistics for the manuscript and writes the CSV with a
``# provenance:`` comment header (read back with ``pd.read_csv(..., comment="#")``).
"""

from javelin.analysis.athlete_validation import run_validation
from javelin.analysis.provenance import model_fingerprint, write_csv
from javelin.data.processor import FLIGHT_DT


def main():
    df = run_validation()

    write_csv("results/athlete_validation.csv", df, source="DataCSV/*.csv",
              dt=FLIGHT_DT, model=model_fingerprint(), shell="men_competition")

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
    print(f"mean |yaw|         : {df['yaw_deg'].abs().mean():.2f} deg "
          f"(max {df['yaw_deg'].abs().max():.2f})")
    print(f"mean range_parab.  : {df['range_projectile'].mean():.2f} m")
    print(f"mean range 6-DOF   : {df['range_tip'].mean():.2f} m")
    print(f"mean delta         : {delta.mean():+.3f} m ({pct.mean():+.2f} %)")
    print(f"max |delta|        : {delta.abs().max():.3f} m")
    print(f"mean alpha_max     : {df['alpha_max_deg'].mean():.2f} deg")


if __name__ == "__main__":
    main()
