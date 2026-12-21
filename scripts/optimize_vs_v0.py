"""
Optimisation study: optimal release parameters as a function of release speed.

Sweeps v0 from 24 to 34 m/s and, for each value, performs a global
optimisation of (theta, alpha).  Reports whether the optimal configuration
depends on release speed.

Usage:
    python scripts/optimize_vs_v0.py
    python scripts/optimize_vs_v0.py --include-spin
"""

import os
import sys
import argparse
import numpy as np
import pandas as pd

from javelin.geometry.segments import mens_competition_javelin
from javelin.geometry.hollow_shell import JavelinHollowShell
from javelin.physics.params import (
    V0, RELEASE_HEIGHT, GRAVITY, RHO_AIR,
    THETA_BOUNDS, ALPHA_BOUNDS,
    GRID_THETA_STEP, GRID_ALPHA_STEP,
)
from javelin.optimization.range_optimizer import maximize_range

# ---------------------------------------------------------------------------
# Parameters
# ---------------------------------------------------------------------------
SHELL = JavelinHollowShell(mens_competition_javelin())
WIND_VELOCITY = None  # still air
INCLUDE_HEIGHT_SWEEP = True

OUTPUT_DIR = "."
CSV_NAME = "optimal_vs_v0.csv"


def run_single(v0, include_spin=False):
    """Run optimisation for a single release speed, returning diagnostics."""
    opt = maximize_range(
        v0, shell=SHELL, gravity=GRAVITY,
        theta_bounds=THETA_BOUNDS, alpha_bounds=ALPHA_BOUNDS,
        omega_axial=0.0, omega_pitch=0.0,
        wind_velocity=WIND_VELOCITY,
        grid_theta_step=GRID_THETA_STEP,
        grid_alpha_step=GRID_ALPHA_STEP,
    )

    attitude = opt["theta_opt"] + opt["alpha_opt"]

    # Re-run the optimal configuration with diagnostics from simulate_release.
    from javelin.dynamics.flight import simulate_release, validate_flight
    diag = simulate_release(
        v0, opt["theta_opt"], opt["alpha_opt"],
        release_height=RELEASE_HEIGHT,
        dt=0.001, t_max=10.0, ground_reference="tip",
    )

    alpha_total = None
    if diag.get("y") is not None and len(diag["y"]) > 0:
        from scipy.spatial.transform import Rotation as R
        y_all = diag["y"]
        alphas = []
        for row in y_all:
            vv = row[3:6]
            sp = np.linalg.norm(vv)
            if sp > 1e-12:
                z_b = R.from_quat(row[6:10]).as_matrix()[:, 2]
                ca = np.clip(np.dot(z_b, vv / sp), -1.0, 1.0)
                alphas.append(np.degrees(np.arccos(ca)))
            else:
                alphas.append(0.0)
        alpha_max = float(np.max(alphas)) if alphas else None
    else:
        alpha_max = None

    valid, reasons = validate_flight(diag)

    row = {
        "v0": v0,
        "theta_opt": opt["theta_opt"],
        "alpha_pitch_opt": opt["alpha_opt"],
        "attitude_opt": attitude,
        "tip_distance_m": diag.get("tip_distance"),
        "com_range_x_m": diag.get("range_com_x"),
        "lateral_drift_z_m": (diag.get("impact_state")[2]
                              if diag.get("impact_state") is not None else None),
        "flight_time_s": diag.get("impact_time"),
        "alpha_max_deg": alpha_max,
        "impact_attitude_deg": diag.get("impact_attitude_deg"),
        "tip_first": diag.get("tip_first"),
        "valid": valid,
        "out_of_validity_reasons": "; ".join(reasons) if reasons else "",
        "grid_theta": opt["grid_theta"],
        "grid_alpha": opt["grid_alpha"],
        "grid_range": opt["grid_range"],
        "n_evaluations": opt["n_evaluations"],
        "optimiser_success": opt["success"],
    }
    return row


def run_height_sweep(v0, heights=None):
    """Sweep release height at a fixed release speed."""
    if heights is None:
        heights = [1.8, 1.9, 2.0, 2.1, 2.2]

    results = []
    for h in heights:
        opt = maximize_range(
            v0, shell=SHELL, gravity=GRAVITY,
            theta_bounds=THETA_BOUNDS, alpha_bounds=ALPHA_BOUNDS,
            omega_axial=0.0, omega_pitch=0.0,
            wind_velocity=WIND_VELOCITY,
            grid_theta_step=GRID_THETA_STEP,
            grid_alpha_step=GRID_ALPHA_STEP,
            release_height=h,
        )
        # Re-run the optimum of this height with a fine time step.
        from javelin.dynamics.flight import simulate_release
        diag = simulate_release(
            v0, opt["theta_opt"], opt["alpha_opt"],
            release_height=h, dt=0.001, t_max=10.0, ground_reference="tip",
        )
        results.append({
            "release_height": h,
            "theta_opt": opt["theta_opt"],
            "alpha_opt": opt["alpha_opt"],
            "tip_distance_m": diag.get("tip_distance"),
            "v0": v0,
        })

    return results


def main():
    parser = argparse.ArgumentParser(description="Optimise release parameters vs v0")
    parser.add_argument("--include-spin", action="store_true",
                        help="Also optimise axial spin")
    parser.add_argument("--output-dir", default=".",
                        help="Output directory")
    parser.add_argument("--v0-min", type=float, default=24.0)
    parser.add_argument("--v0-max", type=float, default=34.0)
    parser.add_argument("--v0-step", type=float, default=1.0)
    args = parser.parse_args()

    out_dir = args.output_dir
    os.makedirs(out_dir, exist_ok=True)

    v0_range = np.arange(args.v0_min, args.v0_max + args.v0_step / 2, args.v0_step)

    print("=" * 70)
    print("OPTIMISATION VS RELEASE SPEED")
    print("=" * 70)
    print(f"  v0 range: {v0_range[0]:.0f} to {v0_range[-1]:.0f} m/s")
    print(f"  Wind: still air")
    print()

    print(f"{'v0':>6s}  {'θ*':>7s}  {'α*':>7s}  {'tip_d':>8s}  "
          f"{'α_max':>7s}  {'valid':>6s}  {'n_eval':>6s}")
    print("-" * 60)

    rows = []
    for v0 in v0_range:
        row = run_single(v0, include_spin=args.include_spin)
        rows.append(row)
        tip = row["tip_distance_m"]
        amax = row["alpha_max_deg"]
        print(f"{v0:6.1f}  {row['theta_opt']:7.3f}  {row['alpha_pitch_opt']:7.3f}  "
              f"{tip:8.3f}  {amax if amax is not None else 0:7.2f}  "
              f"{'OK' if row['valid'] else 'INV':>6s}  "
              f"{row['n_evaluations']:6d}")

    df = pd.DataFrame(rows)
    csv_path = os.path.join(out_dir, CSV_NAME)
    df.to_csv(csv_path, index=False)
    print(f"\nSaved to {csv_path}")

    # --- Height sensitivity ---
    if INCLUDE_HEIGHT_SWEEP:
        print("\n" + "=" * 70)
        print("HEIGHT SENSITIVITY (v0 = 30 m/s)")
        print("=" * 70)
        height_results = run_height_sweep(30.0)
        df_h = pd.DataFrame(height_results)
        h_csv = os.path.join(out_dir, "height_sensitivity.csv")
        df_h.to_csv(h_csv, index=False)
        print(f"Height sensitivity saved to {h_csv}")
        for hr in height_results:
            print(f"  h={hr['release_height']:.1f}m -> tip_d={hr['tip_distance_m']:.2f}m")

    print("\nDone.")


if __name__ == "__main__":
    main()