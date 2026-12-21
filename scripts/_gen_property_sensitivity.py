"""Generate results/property_sensitivity.csv (4 parameters x 3 values).

Usage:
    PYTHONPATH=src python scripts/_gen_property_sensitivity.py

Sweeps run at the still-air optimum of the nominal javelin (v0 = 30 m/s, see
the defaults in pyfly.implements.javelin.studies.property_sensitivity).
"""

import pandas as pd

from pyfly.implements.javelin.studies.property_sensitivity import (
    DEFAULT_ALPHA, DEFAULT_DT, DEFAULT_THETA, DEFAULT_V0, sweep_parameter,
)
from pyfly.analysis.provenance import model_fingerprint, write_csv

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


def main():
    frames = [sweep_parameter(name, values) for name, values in PARAM_SWEEPS]
    df = pd.concat(frames, ignore_index=True)

    write_csv("results/property_sensitivity.csv", df, v0=DEFAULT_V0,
              theta=DEFAULT_THETA, alpha=DEFAULT_ALPHA, dt=DEFAULT_DT,
              model=model_fingerprint(), base="men_competition")

    print(f"rows: {len(df)}  valid: {int(df['valid'].sum())}/{len(df)}")
    for name, _ in PARAM_SWEEPS:
        sub = df[df["parameter"] == name]
        span = sub["tip_range_m"].max() - sub["tip_range_m"].min()
        print(f"  {name:14s}: tip_range {sub['tip_range_m'].min():.3f} .. "
              f"{sub['tip_range_m'].max():.3f} m  (span {span:.3f} m)")


if __name__ == "__main__":
    main()
