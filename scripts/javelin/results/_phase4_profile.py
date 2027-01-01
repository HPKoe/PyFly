"""
Phase 4: Flight profile analysis at v0 = 30 m/s.

Three comparable cases:
  (a) Typical release:    θ=36°, α=5°
  (b) Nose-up comparison: θ=36°, α=8° (not a published optimum)
  (c) Model optimum:      θ*, α* read from results/javelin/optimal_vs_v0.csv at v0=30

Generates results/javelin/phase4_profile_<case>.csv with time-series data and a
diagnostic table (results/javelin/phase4_diagnostic.csv).
"""
import numpy as np
import pandas as pd

from pyfly.implements.javelin import params
from pyfly.analysis.provenance import model_fingerprint, read_csv, write_csv
from pyfly.implements.javelin.aerodynamics import aerodynamic_forces_and_moments
from pyfly.implements.javelin.javelin_class import Javelin
from pyfly.core.equations import update_body_from_state
from pyfly.implements.javelin.flight import simulate_release, validate_flight
from pyfly.core.conventions import FWD, UP, LAT
from scipy.spatial.transform import Rotation as R


V0 = params.V0

# --- Case (c): model optimum derived from results/javelin/optimal_vs_v0.csv ---
_opt = read_csv("results/javelin/optimal_vs_v0.csv")
_row30 = _opt[_opt["v0"] == 30]
if _row30.empty:
    raise SystemExit("results/javelin/optimal_vs_v0.csv has no v0=30 row")
_ref_theta = float(_row30["theta_opt"].iloc[0])
_ref_alpha = float(_row30["alpha_pitch_opt"].iloc[0])
print(f"case (c) from optimal_vs_v0.csv @ v0=30: "
      f"theta*={_ref_theta:.3f} deg, alpha*={_ref_alpha:.3f} deg")
if not bool(_row30["valid"].iloc[0]):
    raise SystemExit("the optimum at v0=30 is not a valid flight")

CASES = {
    "typical":       {"theta": 36.0, "alpha": 5.0},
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

    jav = Javelin.from_hollow_shell(
        params.DEFAULT_SHELL,
        position=y[0, 0:3], velocity=y[0, 3:6], orientation=y[0, 6:10])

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
        update_body_from_state(jav, row)
        a_pitch, beta, _ = jav.pitch_sideslip_decomposition(np.zeros(3))
        alphas_pitch[i], betas[i] = np.degrees([a_pitch, beta])

        # Aerodynamic moment (body frame), as in the simulation
        _, moments[i] = aerodynamic_forces_and_moments(jav, np.zeros(3))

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
        "M_x_Nm": moments[:, 0],
        "M_y_Nm": moments[:, 1],
        "M_z_Nm": moments[:, 2],
    })
    profile_path = f"results/javelin/phase4_profile_{label}.csv"
    write_csv(profile_path, csv_data, model=model_fingerprint(),
              script="_phase4_profile.py")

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
        "impact_speed_ms": float(np.linalg.norm(imp[3:6])) if imp is not None else None,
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
diagnostic_path = "results/javelin/phase4_diagnostic.csv"
write_csv(diagnostic_path, df, model=model_fingerprint(),
          script="_phase4_profile.py")
print(f"\n{'='*60}")
print("DIAGNOSTIC TABLE")
print(f"{'='*60}")
print(df.to_string(index=False))
