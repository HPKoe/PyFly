"""Generate results/property_sensitivity.csv (4 parameters x 3 values).

Usage:
    PYTHONPATH=src python scripts/_gen_property_sensitivity.py

Sweeps run at the nominal still-air optimum (v0=30 m/s, theta=45 deg,
alpha=0 deg) with the corrected 6-DOF model.
"""

import subprocess
from pathlib import Path

import pandas as pd

from javelin.analysis.property_sensitivity import sweep_parameter

PARAM_SWEEPS = [
    # WA window: m = 0.795-0.805 kg (factors on the nominal 0.8006 kg)
    ("mass_scale", [0.99375, 1.0, 1.00625]),
    # WA window: L = 2.60-2.70 m (factors on the nominal 2.620 m)
    ("length_scale", [2.60 / 2.620, 1.0, 2.70 / 2.620]),
    # WA window: x_com = 0.90-1.06 m from the tip (targets; nominal 0.936)
    ("com_shift", [0.90, 0.936, 1.06]),
    # No WA range for I_perp: +/-10 % engineering range (design decision 4)
    ("inertia_scale", [0.9, 1.0, 1.1]),
]


def git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:
        return "unknown"


def main():
    frames = [sweep_parameter(name, values) for name, values in PARAM_SWEEPS]
    df = pd.concat(frames, ignore_index=True)

    out = Path("results/property_sensitivity.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    header = (
        f"# provenance: commit={git_commit()} v0=30.0 theta=45.0 alpha=0.0 "
        f"model=corrected-6dof dt=0.002 base=men_competition no_area_sweep"
    )
    with open(out, "w") as f:
        f.write(header + "\n")
        df.to_csv(f, index=False)

    print(f"rows: {len(df)}  valid: {int(df['valid'].sum())}/{len(df)}")
    for name, _ in PARAM_SWEEPS:
        sub = df[df["parameter"] == name]
        span = sub["tip_range_m"].max() - sub["tip_range_m"].min()
        print(f"  {name:14s}: tip_range {sub['tip_range_m'].min():.3f} .. "
              f"{sub['tip_range_m'].max():.3f} m  (span {span:.3f} m)")
    print(f"written: {out}")


if __name__ == "__main__":
    main()
