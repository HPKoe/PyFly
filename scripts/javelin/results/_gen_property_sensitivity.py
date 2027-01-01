"""Generate results/javelin/property_sensitivity.csv (4 parameters x 3 values).

Usage:
    PYTHONPATH=src python scripts/javelin/results/_gen_property_sensitivity.py

Sweeps run at the still-air optimum of the nominal javelin (v0 = 30 m/s, see
the defaults in pyfly.implements.javelin.studies.property_sensitivity).
"""

import pandas as pd

from pyfly.implements.javelin import params
from pyfly.implements.javelin.studies.property_sensitivity import (
    DEFAULT_DT, DEFAULT_V0, sweep_parameter,
)
from pyfly.analysis.provenance import model_fingerprint, read_csv, write_csv

_NOMINAL = params.DEFAULT_SHELL
PARAM_SWEEPS = [
    # Rules: at least 0.800 kg; the nominal javelin has 0.810 kg.
    ("mass_scale", [0.800 / _NOMINAL.mass, 1.0, 0.815 / _NOMINAL.mass]),
    # Rules: L = 2.60-2.70 m (factors on the nominal length)
    ("length_scale", [2.60 / _NOMINAL.length, 1.0, 2.70 / _NOMINAL.length]),
    # Rules: x_com = 0.90-1.06 m from the tip (targets); the nominal javelin
    # sits at the rear limit, so the middle value is the middle of the range
    ("com_shift", [0.90, 0.98, round(_NOMINAL.com_from_tip, 4)]),
    # No WA range for I_perp: +/-10 % engineering range (design decision 4)
    ("inertia_scale", [0.9, 1.0, 1.1]),
]


def still_air_optimum(v0=DEFAULT_V0):
    """Release angles of the optimum at v0, from results/javelin/optimal_vs_v0.csv."""
    opt = read_csv("results/javelin/optimal_vs_v0.csv")
    row = opt[opt["v0"] == v0].iloc[0]
    return float(row["theta_opt"]), float(row["alpha_pitch_opt"])


def main():
    theta, alpha = still_air_optimum()
    frames = [sweep_parameter(name, values, theta_deg=theta, alpha_deg=alpha)
              for name, values in PARAM_SWEEPS]
    df = pd.concat(frames, ignore_index=True)

    write_csv("results/javelin/property_sensitivity.csv", df, v0=DEFAULT_V0,
              theta=f"{theta:.3f}", alpha=f"{alpha:.3f}", dt=DEFAULT_DT,
              model=model_fingerprint(), base="men_competition")

    print(f"rows: {len(df)}  valid: {int(df['valid'].sum())}/{len(df)}")
    for name, _ in PARAM_SWEEPS:
        sub = df[df["parameter"] == name]
        span = sub["tip_range_m"].max() - sub["tip_range_m"].min()
        print(f"  {name:14s}: tip_range {sub['tip_range_m'].min():.3f} .. "
              f"{sub['tip_range_m'].max():.3f} m  (span {span:.3f} m)")


if __name__ == "__main__":
    main()
