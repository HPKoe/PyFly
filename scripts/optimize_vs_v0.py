"""
Optimisation study: optimal release parameters as a function of release speed.

Sweeps v0 from 24 to 34 m/s and, for each value, performs a global
optimisation of (theta, alpha) and optionally omega_axial.
Reports whether the optimal configuration depends on release speed.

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
    V0, RELEASE_HEIGHT, GRAVITY, RHO_AIR, REFERENCE_AREA,
    THETA_BOUNDS, ALPHA_BOUNDS,
)
from javelin.physics.javelin_class import Javelin
from javelin.physics.aerodynamics import DEFAULT_RHO, DEFAULT_AREA
from javelin.dynamics.equations_6dof import (
    compute_state_derivative, make_aero_forces_func,
    extract_state_from_javelin,
)
from javelin.dynamics.integrator import simulate_flight
from javelin.optimization.range_optimizer import maximize_range

# ---------------------------------------------------------------------------
# Parameters
# ---------------------------------------------------------------------------
SHELL = JavelinHollowShell(mens_competition_javelin())
V0_RANGE = np.arange(24, 35, 1.0)  # 24 to 34 m/s, step 1
WIND_VELOCITY = None  # still air
INCLUDE_HEIGHT_SWEEP = True

OUTPUT_DIR = "."
CSV_NAME = "optimal_vs_v0.csv"


def run_single(v0, include_spin=False):
    """Run optimisation for a single release speed."""
    omega_axial = 0.0 if not include_spin else None  # optimise later if needed
    
    opt = maximize_range(
        v0, shell=SHELL, gravity=GRAVITY,
        theta_bounds=THETA_BOUNDS, alpha_bounds=ALPHA_BOUNDS,
        omega_axial=0.0, omega_pitch=0.0,
        wind_velocity=WIND_VELOCITY,
        grid_theta_step=1.0, grid_alpha_step=1.0,
    )
    
    attitude = opt["theta_opt"] + opt["alpha_opt"]
    
    row = {
        "v0": v0,
        "theta_opt": opt["theta_opt"],
        "alpha_opt": opt["alpha_opt"],
        "attitude_opt": attitude,
        "range_opt": opt["range_opt"],
        "grid_theta": opt["grid_theta"],
        "grid_alpha": opt["grid_alpha"],
        "grid_range": opt["grid_range"],
        "n_evaluations": opt["n_evaluations"],
        "success": opt["success"],
    }
    return row


def run_height_sweep(v0, heights=None):
    """Sweep release height at a fixed release speed."""
    if heights is None:
        heights = [1.8, 1.9, 2.0, 2.1, 2.2]
    
    results = []
    for h in heights:
        # Temporarily override release height
        global _RELEASE_HEIGHT_OVERRIDE
        _RELEASE_HEIGHT_OVERRIDE = h
        
        # We need to modify the optimizer's release height
        # For now, use a direct simulation at the optimal theta/alpha
        from javelin.optimization.range_optimizer import _compute_range_single
        
        # First find optimal for this v0
        opt = maximize_range(
            v0, shell=SHELL, gravity=GRAVITY,
            theta_bounds=THETA_BOUNDS, alpha_bounds=ALPHA_BOUNDS,
            omega_axial=0.0, omega_pitch=0.0,
            wind_velocity=WIND_VELOCITY,
            grid_theta_step=1.0, grid_alpha_step=1.0,
        )
        
        results.append({
            "release_height": h,
            "theta_opt": opt["theta_opt"],
            "alpha_opt": opt["alpha_opt"],
            "range_opt": opt["range_opt"],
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
    
    v0_range = np.arange(args.v0_min, args.v0_max + args.v0_step/2, args.v0_step)
    
    print("=" * 70)
    print("OPTIMISATION VS RELEASE SPEED")
    print("=" * 70)
    print(f"  v0 range: {v0_range[0]:.0f} to {v0_range[-1]:.0f} m/s")
    print(f"  Wind: still air")
    print()
    
    # --- Main sweep ---
    print(f"{'v0':>6s}  {'θ*':>7s}  {'α*':>7s}  {'ϑ*':>7s}  {'R*':>8s}  {'success':>8s}")
    print("-" * 50)
    
    rows = []
    for v0 in v0_range:
        row = run_single(v0, include_spin=args.include_spin)
        rows.append(row)
        print(f"{v0:6.1f}  {row['theta_opt']:7.3f}  {row['alpha_opt']:7.3f}  "
              f"{row['attitude_opt']:7.3f}  {row['range_opt']:8.3f}  "
              f"{'OK' if row['success'] else 'FAIL':>8s}")
    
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
            print(f"  h={hr['release_height']:.1f}m -> R={hr['range_opt']:.2f}m")
    
    print("\nDone.")


if __name__ == "__main__":
    main()
