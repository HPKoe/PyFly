"""
Generate results/optimal_vs_v0.csv: optimisation results vs release speed.
"""
import sys, time, subprocess
from datetime import datetime
import numpy as np, pandas as pd
sys.path.insert(0, 'src')

from javelin.optimization.range_optimizer import maximize_range
from javelin.geometry.hollow_shell import JavelinHollowShell
from javelin.geometry.segments import mens_competition_javelin
from javelin.physics.params import RELEASE_HEIGHT, GRAVITY
from javelin.dynamics.flight import simulate_release, validate_flight
from scipy.spatial.transform import Rotation as R


def provenance_header(script):
    """First-line CSV comment: commit + timestamp + generating script."""
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], text=True,
            stderr=subprocess.DEVNULL).strip()
    except Exception:
        commit = "unknown"
    return (f"# provenance: commit={commit} "
            f"generated={datetime.now().isoformat(timespec='seconds')} "
            f"script={script}")

SHELL = JavelinHollowShell(mens_competition_javelin())
COARSE = {"grid_theta_step": 5.0, "grid_alpha_step": 5.0}

rows = []
for v0 in range(24, 35):
    t0 = time.time()
    opt = maximize_range(v0, shell=SHELL, gravity=GRAVITY, **COARSE)
    t1 = time.time()

    diag = simulate_release(
        v0, opt["theta_opt"], opt["alpha_opt"],
        release_height=RELEASE_HEIGHT, dt=0.001, t_max=10.0,
    )
    y = diag.get("y")
    alpha_max = None
    if y is not None and len(y) > 0:
        alphas = []
        for row in y:
            vv = row[3:6]
            sp = np.linalg.norm(vv)
            if sp > 1e-12:
                zb = R.from_quat(row[6:10]).as_matrix()[:, 2]
                alphas.append(
                    np.degrees(np.arccos(np.clip(np.dot(zb, vv / sp), -1.0, 1.0))))
            else:
                alphas.append(0.0)
        alpha_max = float(np.max(alphas)) if alphas else None

    valid, reasons = validate_flight(diag)
    tip = diag.get("tip_distance")
    imp = diag.get("impact_state")
    lat_z = float(imp[2]) if imp is not None else None

    row = {
        "v0": v0,
        "theta_opt": opt["theta_opt"],
        "alpha_pitch_opt": opt["alpha_opt"],
        "tip_distance_m": tip,
        "com_range_x_m": diag.get("range_com_x"),
        "lateral_drift_z_m": lat_z,
        "flight_time_s": diag.get("impact_time"),
        "alpha_max_deg": alpha_max,
        "impact_attitude_deg": diag.get("impact_attitude_deg"),
        "tip_first": diag.get("tip_first"),
        "valid": valid,
        "n_evaluations": opt["n_evaluations"],
        "optimiser_success": opt["success"],
    }
    rows.append(row)
    t_str = f"{t1-t0:.1f}s"
    print(f"v0={v0:2d}  θ*={opt['theta_opt']:.2f}  α*={opt['alpha_opt']:.2f}  "
          f"tip={tip:.2f}m  α_max={alpha_max}  {t_str:>6s}  "
          f"{'OK' if valid else 'INV'}")

df = pd.DataFrame(rows)
csv_path = "results/optimal_vs_v0.csv"
with open(csv_path, "w") as f:
    f.write(provenance_header("_gen_optimal_vs_v0.py") + "\n")
    df.to_csv(f, index=False)
print(f"\nSaved {csv_path} ({len(rows)} rows)")
print(df[["v0", "theta_opt", "alpha_pitch_opt", "tip_distance_m", "valid"]].to_string())