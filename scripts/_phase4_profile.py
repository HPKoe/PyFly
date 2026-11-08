"""
Phase 4: Flight profile analysis at v0 = 30 m/s.

Three comparable cases:
  (a) Typical athlete:    θ=36°, α=5°
  (b) Literature optimum: θ=36°, α=8°  (Best et al. 1995)
  (c) Model optimum:      θ*, α* read from results/optimal_vs_v0.csv at
      v0=30 (≈45°, 0°); asserted within one grid cell of 45°/0°.

Generates results/phase4_profile_<case>.csv with time-series data and a
diagnostic table (results/phase4_diagnostic.csv).
"""
import sys, os, time, subprocess
from datetime import datetime
import numpy as np, pandas as pd
sys.path.insert(0, 'src')

from javelin.physics import params
from javelin.dynamics.flight import simulate_release, validate_flight
from javelin.physics.conventions import FWD, UP, LAT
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


def write_csv(path, df, script):
    with open(path, "w") as f:
        f.write(provenance_header(script) + "\n")
        df.to_csv(f, index=False)


V0 = 30.0

# --- Case (c): model optimum derived from results/optimal_vs_v0.csv ---
_opt = pd.read_csv("results/optimal_vs_v0.csv", comment="#")
_row30 = _opt[_opt["v0"] == 30]
if _row30.empty:
    raise SystemExit("results/optimal_vs_v0.csv has no v0=30 row")
_ref_theta = float(_row30["theta_opt"].iloc[0])
_ref_alpha = float(_row30["alpha_pitch_opt"].iloc[0])
print(f"case (c) from optimal_vs_v0.csv @ v0=30: "
      f"theta*={_ref_theta:.3f} deg, alpha*={_ref_alpha:.3f} deg")
GRID_HALF = 2.5  # half of the 5 deg optimisation grid cell
assert abs(_ref_theta - 45.0) <= GRID_HALF, _ref_theta
assert abs(_ref_alpha - 0.0) <= GRID_HALF, _ref_alpha

CASES = {
    "athlete":       {"theta": 36.0, "alpha": 5.0},
    "literature":    {"theta": 36.0, "alpha": 8.0},
    "model_optimum": {"theta": _ref_theta, "alpha": _ref_alpha},
}

rows = []
for label, cfg in CASES.items():
    print(f"\n--- {label} ---")
    result = simulate_release(
        V0, cfg["theta"], cfg["alpha"],
        release_height=params.RELEASE_HEIGHT,
        dt=0.001, t_max=10.0, ground_reference="tip",
    )

    y = result["y"]
    t_arr = result["t"]
    if y is None or t_arr is None:
        print("  FAILED: no trajectory")
        continue

    # Extract time series diagnostics
    n = len(t_arr)
    alphas_total = np.zeros(n)
    alphas_pitch = np.zeros(n)
    betas = np.zeros(n)
    speeds = np.zeros(n)
    attitudes = np.zeros(n)
    flight_path_angles = np.zeros(n)
    q_dyn = np.zeros(n)
    moments = np.zeros((n, 3))

    for i in range(n):
        row = y[i]
        v = row[3:6]
        q_quat = row[6:10]
        w = row[10:13]
        sp = np.linalg.norm(v)
        speeds[i] = sp

        rot = R.from_quat(q_quat)
        z_b = rot.as_matrix()[:, 2]

        # Total AoA
        if sp > 1e-12:
            v_hat = v / sp
            cos_a = np.clip(np.dot(z_b, v_hat), -1.0, 1.0)
            alphas_total[i] = np.degrees(np.arccos(cos_a))
        else:
            alphas_total[i] = 0.0

        # Attitude: angle between z_b and horizontal
        attitudes[i] = np.degrees(np.arcsin(np.clip(z_b[UP], -1.0, 1.0)))

        # Flight path angle: elevation of velocity vector
        if sp > 1e-12:
            flight_path_angles[i] = np.degrees(np.arcsin(np.clip(v[UP] / sp, -1.0, 1.0)))
        else:
            flight_path_angles[i] = attitudes[i]

        # Dynamic pressure
        q_dyn[i] = 0.5 * params.RHO_AIR * sp ** 2

        # Pitch and sideslip decomposition
        z_world = np.array([0.0, 1.0, 0.0])
        cross_axis = np.cross(z_b, z_world)
        cross_norm = np.linalg.norm(cross_axis)
        if cross_norm > 1e-12 and sp > 1e-12:
            y_p = cross_axis / cross_norm
            x_p = np.cross(y_p, z_b)
            x_p = x_p / np.linalg.norm(x_p)
            v_hat = v / sp
            u = float(np.dot(v_hat, z_b))
            w_p = float(np.dot(v_hat, x_p))
            s = float(np.dot(v_hat, y_p))
            alphas_pitch[i] = np.degrees(np.arctan2(w_p, u))
            betas[i] = np.degrees(np.arcsin(np.clip(s, -1.0, 1.0)))
        else:
            alphas_pitch[i] = alphas_total[i] if sp > 1e-12 else 0.0
            betas[i] = 0.0

        # Pitching moment (body frame)
        if sp > 1e-12:
            v_hat = v / sp
            z_perp = z_b - np.dot(z_b, v_hat) * v_hat
            z_perp_n = np.linalg.norm(z_perp)
            cd = params.drag_coefficient_men(alphas_total[i])
            cl = params.lift_coefficient_men(alphas_total[i])
            area = params.REFERENCE_AREA
            q = q_dyn[i] * area

            f_drag_w = -cd * q * v_hat
            if z_perp_n > params.LIFT_DIRECTION_EPS:
                e_lift = z_perp / z_perp_n
                f_lift_w = cl * q * e_lift
            else:
                f_lift_w = np.zeros(3)
            f_world = f_drag_w + f_lift_w
            f_body = rot.as_matrix().T @ f_world
            r_cp = np.array([0.0, 0.0, params.CP_OFFSET])
            moments[i] = np.cross(r_cp, f_body)
        else:
            moments[i] = np.zeros(3)

    # Impact state
    imp = result["impact_state"]
    tip_dist = result.get("tip_distance")
    com_x = result.get("range_com_x")
    valid, reasons = validate_flight(result)
    lat_drift = float(imp[LAT]) if imp is not None else None
    att_impact = float(result.get("impact_attitude_deg") or 0.0)
    flight_time = result.get("impact_time")
    alpha_max = result.get("alpha_max_deg")

    # Save per-case CSV
    csv_data = pd.DataFrame({
        "t_s": t_arr,
        "x_m": y[:, FWD],
        "y_m": y[:, UP],
        "z_m": y[:, LAT],
        "vx_ms": y[:, 3],
        "vy_ms": y[:, 4],
        "vz_ms": y[:, 5],
        "speed_ms": speeds,
        "flight_path_deg": flight_path_angles,
        "attitude_deg": attitudes,
        "alpha_total_deg": alphas_total,
        "alpha_pitch_deg": alphas_pitch,
        "beta_deg": betas,
        "q_dyn_Pa": q_dyn,
        "M_x_Nm": moments[:, FWD],
        "M_y_Nm": moments[:, UP],
        "M_z_Nm": moments[:, LAT],
    })
    profile_path = f"results/phase4_profile_{label}.csv"
    write_csv(profile_path, csv_data, "_phase4_profile.py")
    print(f"  Saved {profile_path} ({len(t_arr)} points)")

    # Diagnostic row
    row_data = {
        "case": label,
        "theta_deg": cfg["theta"],
        "alpha_deg": cfg["alpha"],
        "tip_distance_m": tip_dist,
        "com_range_x_m": com_x,
        "lateral_drift_z_m": lat_drift,
        "flight_time_s": flight_time,
        "alpha_max_deg": alpha_max,
        "impact_attitude_deg": att_impact,
        "max_height_m": float(np.max(y[:, UP])),
        "impact_speed_ms": float(np.linalg.norm(y[-1, 3:6])) if len(y) > 0 else None,
        "tip_first": result.get("tip_first"),
        "valid": valid,
        "validity_reasons": "; ".join(reasons) if reasons else "",
    }
    rows.append(row_data)
    print(f"  tip={tip_dist:.2f}m  α_max={alpha_max:.2f}°  "
          f"t={flight_time:.2f}s  valid={valid}")
    if reasons:
        print(f"  reasons: {reasons}")

# Diagnostic table
df = pd.DataFrame(rows)
diagnostic_path = "results/phase4_diagnostic.csv"
write_csv(diagnostic_path, df, "_phase4_profile.py")
print(f"\n{'='*60}")
print("DIAGNOSTIC TABLE")
print(f"{'='*60}")
print(df.to_string(index=False))
print(f"\nSaved {diagnostic_path}")