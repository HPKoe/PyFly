"""Phase 0 audit: reproduce the findings of Fix_7.11.2026 without modifying production code.

Run with:
    source venv/bin/activate
    PYTHONPATH=src python audit/phase0.py

Outputs are written under audit/ and summarised in audit/phase0_report.md.
"""

import json
import os
import sys
from datetime import datetime

import numpy as np
from scipy.spatial.transform import Rotation as R

from javelin.geometry.segments import mens_competition_javelin
from javelin.geometry.hollow_shell import JavelinHollowShell
from javelin.physics.javelin_class import Javelin
from javelin.physics import params
from javelin.physics import aerodynamics
from javelin.dynamics.equations_6dof import (
    compute_state_derivative,
    make_aero_forces_func,
    extract_state_from_javelin,
)
from javelin.dynamics.integrator import simulate_flight

AUDIT_DIR = os.path.dirname(os.path.abspath(__file__))
SHELL = JavelinHollowShell(mens_competition_javelin())
V0 = 30.0
H0 = 2.0
DT = 0.001


def alpha_series(y, shell):
    """Total AoA [deg] for each state row, using the state quaternion (scipy order)."""
    out = []
    for row in y:
        v = row[3:6]
        speed = np.linalg.norm(v)
        if speed < 1e-12:
            out.append(0.0)
            continue
        rot = R.from_quat(row[6:10])
        z_b = rot.as_matrix()[:, 2]
        cos_a = np.clip(np.dot(z_b, v / speed), -1.0, 1.0)
        out.append(np.degrees(np.arccos(cos_a)))
    return np.asarray(out)


def run_planar_case(theta_deg, alpha_deg):
    theta = np.radians(theta_deg)
    alpha = np.radians(alpha_deg)
    velocity = [V0 * np.cos(theta), V0 * np.sin(theta), 0.0]
    attitude = theta + alpha
    orientation = [np.cos(attitude), np.sin(attitude), 0.0]

    jav = Javelin.from_hollow_shell(
        shell=SHELL,
        position=[0.0, H0, 0.0],
        velocity=velocity,
        orientation=orientation,
        angular_velocity_body=[0.0, 0.0, 0.0],
    )
    aero = make_aero_forces_func(
        jav, params.RHO_AIR, params.REFERENCE_AREA,
        use_men_coefficients=True, wind_velocity=None,
    )

    def rhs(t, y):
        return compute_state_derivative(
            t, y, jav.mass, jav.I_perp, jav.I_parallel,
            gravity=params.GRAVITY, aero_forces_func=aero,
        )

    state0 = extract_state_from_javelin(jav)
    res = simulate_flight(rhs, state0, dt=DT, t_max=10.0, method="rk4")
    if not res["success"]:
        return {
            "theta_deg": theta_deg, "alpha_deg": alpha_deg,
            "success": False, "failure_reason": res.get("failure_reason"),
        }

    impact = res["impact_state"]
    rot = R.from_quat(impact[6:10])
    z_b = rot.as_matrix()[:, 2]
    r_tip = impact[0:3] + jav.com_from_front * z_b
    alphas = alpha_series(res["y"], SHELL)
    frac_over_90 = float(np.mean(alphas > 90.0))
    return {
        "theta_deg": theta_deg,
        "alpha_deg": alpha_deg,
        "success": True,
        "range_x_com_m": float(impact[0]),
        "tip_distance_m": float(np.hypot(r_tip[0], r_tip[2])),
        "lateral_drift_z_m": float(impact[2]),
        "lateral_drift_tip_m": float(r_tip[2]),
        "flight_time_s": float(res["impact_time"]),
        "alpha_final_deg": float(alphas[-1]),
        "alpha_max_deg": float(np.max(alphas)),
        "fraction_alpha_over_90": frac_over_90,
    }


def p0_a():
    cases = [(36.0, 8.0), (36.0, 0.0), (36.0, -8.0),
             (44.5, -7.1), (39.0, -5.0)]
    return [run_planar_case(th, al) for th, al in cases]


def p0_a2():
    """Isolated aerodynamic force for a vertical-plane configuration."""
    theta = np.radians(36.0)
    alpha10 = np.radians(10.0)
    attitude = theta + alpha10
    jav = Javelin.from_hollow_shell(
        shell=SHELL,
        position=[0.0, H0, 0.0],
        velocity=[V0 * np.cos(theta), V0 * np.sin(theta), 0.0],
        orientation=[np.cos(attitude), np.sin(attitude), 0.0],
    )
    state = extract_state_from_javelin(jav)
    aero = make_aero_forces_func(
        jav, params.RHO_AIR, params.REFERENCE_AREA,
        use_men_coefficients=True, wind_velocity=None,
    )
    f_body, m_body = aero(state)
    f_world = jav.rotation.as_matrix() @ f_body
    return {
        "force_body": f_body.tolist(),
        "force_world": f_world.tolist(),
        "lateral_world_component": float(f_world[2]),
        "lift_dot_up": float(f_world[1]),
    }


def p0_b():
    """Identity orientation, body yaw rate +1 rad/s, 1 s, no forces."""
    jav = Javelin.from_hollow_shell(
        shell=SHELL,
        position=[0.0, 0.0, 0.0],
        velocity=[0.0, 0.0, 0.0],
        orientation=[1.0, 0.0, 0.0, 0.0],  # scipy [x,y,z,w] identity
        angular_velocity_body=[0.0, 1.0, 0.0],
    )

    def rhs(t, y):
        return compute_state_derivative(
            t, y, jav.mass, jav.I_perp, jav.I_parallel,
            gravity=0.0, aero_forces_func=None,
        )

    state0 = extract_state_from_javelin(jav)
    res = simulate_flight(rhs, state0, dt=DT, t_max=1.0, method="rk4")
    final = res["y"][-1]
    rot = R.from_quat(final[6:10])
    rotvec = rot.as_rotvec()
    angle = np.degrees(np.linalg.norm(rotvec))
    axis = rotvec / np.linalg.norm(rotvec) if np.linalg.norm(rotvec) > 0 else np.zeros(3)
    return {
        "rotation_vector_rad": rotvec.tolist(),
        "angle_deg": float(angle),
        "axis": axis.tolist(),
        "expected": "angle +57.2958 deg about +Y (body lateral axis)",
    }


def _symmetry_for_csv(path):
    if not os.path.exists(path):
        return {"error": f"missing {path}"}
    import pandas as pd
    df = pd.read_csv(path)
    by_phi = {float(r["phi_wind_deg"]): r for _, r in df.iterrows()}
    deltas = []
    for phi, row in sorted(by_phi.items()):
        if phi > 180:
            continue
        other = by_phi.get((360.0 - phi) % 360.0)
        if other is None:
            continue
        deltas.append({
            "phi_deg": phi,
            "range_phi": float(row["range_opt"]),
            "range_minus_phi": float(other["range_opt"]),
            "delta_m": float(row["range_opt"] - other["range_opt"]),
        })
    max_row = max(deltas, key=lambda d: abs(d["delta_m"])) if deltas else None
    example = next((d for d in deltas if d["phi_deg"] == 90.0), None)
    return {"path": os.path.relpath(path, os.path.dirname(AUDIT_DIR)),
            "pairs": deltas, "max_abs_delta": max_row,
            "example_90_270": example}


def p0_e():
    root = os.path.dirname(AUDIT_DIR)
    return {
        "root_csv_v0_22": _symmetry_for_csv(os.path.join(root, "optimal_per_wind.csv")),
        "v0_30_csv": _symmetry_for_csv(
            os.path.join(root, "results_v0_30", "optimal_per_wind.csv")),
    }


def p0_f():
    """Print reference areas actually used and drag at 30 m/s, alpha=0."""
    jav = Javelin.from_hollow_shell(
        shell=SHELL,
        position=[0.0, H0, 0.0],
        velocity=[V0, 0.0, 0.0],
        orientation=[1.0, 0.0, 0.0],
    )
    state = extract_state_from_javelin(jav)
    aero_param_area = make_aero_forces_func(
        jav, params.RHO_AIR, params.REFERENCE_AREA,
        use_men_coefficients=True, wind_velocity=None,
    )
    f_body, _ = aero_param_area(state)
    f_world = jav.rotation.as_matrix() @ f_body
    rho = params.RHO_AIR
    cd0 = params.drag_coefficient_men(0.0)
    q_pa = 0.5 * rho * V0**2
    return {
        "params_REFERENCE_AREA_m2": float(params.REFERENCE_AREA),
        "aerodynamics_DEFAULT_AREA_m2": float(aerodynamics.DEFAULT_AREA),
        "area_used_by_caller_param_m2": float(params.REFERENCE_AREA),
        "drag_force_at_30ms_alpha0_N": float(-f_world[0]),
        "expected_from_closed_form_N": float(cd0 * q_pa * params.REFERENCE_AREA),
        "table2_v4_declared_A_ref_m2": 4.91e-4,
        "ratio_to_table2": float(params.REFERENCE_AREA / 4.91e-4),
    }


def p0_d():
    """Check whether run_height_sweep responds to release height."""
    sys.path.insert(0, os.path.join(os.path.dirname(AUDIT_DIR), "scripts"))
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "optimize_vs_v0", os.path.join(os.path.dirname(AUDIT_DIR), "scripts", "optimize_vs_v0.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    source = open(mod.__file__).read()
    override_assignments = source.count("_RELEASE_HEIGHT_OVERRIDE")
    rows = mod.run_height_sweep(30.0, heights=[1.8, 2.2])
    return {
        "override_symbol_occurrences_in_source": override_assignments,
        "results": rows,
        "ranges": [r["range_opt"] for r in rows],
        "identical": bool(abs(rows[0]["range_opt"] - rows[1]["range_opt"]) < 1e-12),
    }


def main():
    started = datetime.now().isoformat()
    results = {}
    for name, fn in [
        ("P0-A_planarity", p0_a),
        ("P0-A2_force_geometry", p0_a2),
        ("P0-B_quaternion", p0_b),
        ("P0-E_symmetry", p0_e),
        ("P0-F_area", p0_f),
        ("P0-D_height", p0_d),
    ]:
        print(f"=== {name} ===", flush=True)
        try:
            results[name] = fn()
            print(json.dumps(results[name], indent=2, default=str), flush=True)
        except Exception as exc:  # audit must keep going
            results[name] = {"error": repr(exc)}
            print(f"ERROR: {exc!r}", flush=True)
        print(flush=True)

    payload = {"started": started, "finished": datetime.now().isoformat(),
               "results": results}
    out = os.path.join(AUDIT_DIR, "phase0_results.json")
    with open(out, "w") as fh:
        json.dump(payload, fh, indent=2)
    print(f"Wrote {out}")
    return results


if __name__ == "__main__":
    main()
