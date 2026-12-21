"""
CSV data processing pipeline for javelin throw analysis.

Reads athlete CSV files from marker-based motion capture (300 Hz),
applies Y↔Z coordinate correction, computes kinematics, fits the
three-regime acceleration model, and calculates launch metrics.

Coordinate convention (canonical):
    X = horizontal throw direction
    Y = vertical (up)
    Z = lateral (right)

Legacy CSV columns contain a Y↔Z swap:
    CG_JAVY → canonical Z
    CG_JAVZ → canonical Y
This module applies the correction transparently.
"""

import numpy as np
import pandas as pd
from scipy.interpolate import CubicSpline
from pathlib import Path

from javelin.dynamics.acceleration import (
    fit_acceleration_model,
    compute_energy_transfer,
    compute_launch_parameters,
)
from javelin.dynamics.equations_6dof import (
    compute_state_derivative,
    make_aero_forces_func,
    extract_state_from_javelin,
    update_javelin_from_state,
)
from javelin.dynamics.integrator import simulate_flight
from javelin.physics.javelin_class import Javelin
from javelin.physics.aerodynamics import DEFAULT_RHO, DEFAULT_AREA
from javelin.geometry.segments import mens_competition_javelin
from javelin.geometry.hollow_shell import JavelinHollowShell


DEFAULT_DT = 1.0 / 300.0
DEFAULT_G = 9.81267
DEFAULT_MASS = 0.814
DEFAULT_CP_OFFSET = 0.2


def _validate_value(x):
    """Check if a value should be considered valid (not NaN, not zero)."""
    return not (np.isnan(x) or x == 0)


def process_csv(filepath, mass=DEFAULT_MASS, gravity=DEFAULT_G,
                cp_offset=DEFAULT_CP_OFFSET, dt=DEFAULT_DT,
                use_6dof_range=True):
    """
    Process a single athlete CSV file and compute launch metrics.

    Parameters
    ----------
    filepath : str or Path
        Path to the CSV file.
    mass : float
        Athlete + javelin mass [kg]. Default 0.814.
    gravity : float
        Gravitational acceleration [m/s²]. Default 9.81267.
    cp_offset : float
        CP-COM offset [m]. Default 0.2.
    dt : float
        Sampling interval [s]. Default 1/300.
    use_6dof_range : bool
        If True, compute 6-DOF flight simulation range.

    Returns
    -------
    dict
        Launch metrics dictionary.
    """
    filepath = Path(filepath)
    label = filepath.stem

    # ------------------------------------------------------------------
    # 1. Read CSV with Y↔Z correction
    # ------------------------------------------------------------------
    df = pd.read_csv(filepath, sep=",", engine="python",
                     na_values=["", " ", "NaN"], on_bad_lines="warn")

    # Legacy column mapping: CG_JAVY → Z, CG_JAVZ → Y
    x_col = df["CG_JAVX"].values
    y_col = df["CG_JAVZ"].values  # CG_JAVZ is actually world Y (vertical)
    z_col = df["CG_JAVY"].values  # CG_JAVY is actually world Z (lateral)
    fx_col = df["JAV_FX"].values
    fy_col = df["JAV_FZ"].values  # JAV_FZ → world Y
    fz_col = df["JAV_FY"].values  # JAV_FY → world Z

    # ------------------------------------------------------------------
    # 2. Clean data
    # ------------------------------------------------------------------
    valid_mask = np.ones(len(df), dtype=bool)
    for arr in [x_col, y_col, z_col, fx_col, fy_col, fz_col]:
        valid_mask &= np.array([_validate_value(v) for v in arr])

    t = np.arange(len(df)) * dt
    t = t[valid_mask]
    x = x_col[valid_mask]
    y = y_col[valid_mask]
    z = z_col[valid_mask]
    fx = fx_col[valid_mask]
    fy = fy_col[valid_mask]
    fz = fz_col[valid_mask]

    # Sort by time (already sorted, but ensure)
    sort_idx = np.argsort(t)
    t, x, y, z, fx, fy, fz = [arr[sort_idx] for arr in
                               [t, x, y, z, fx, fy, fz]]

    if len(t) < 10:
        raise ValueError(f"Too few valid data points in {filepath}: {len(t)}")

    # ------------------------------------------------------------------
    # 3. Velocities and accelerations
    # ------------------------------------------------------------------
    vx = np.gradient(x, dt)
    vy = np.gradient(y, dt)
    vz = np.gradient(z, dt)
    speed = np.sqrt(vx**2 + vy**2 + vz**2)

    ax = np.gradient(vx, dt)
    ay = np.gradient(vy, dt)
    az = np.gradient(vz, dt)
    a_total = np.sqrt(ax**2 + ay**2 + az**2)

    # ------------------------------------------------------------------
    # 4. Attack angle (from front-tip and COM positions)
    # ------------------------------------------------------------------
    dx_f = fx - x
    dy_f = fy - y
    dz_f = fz - z
    dist_f = np.sqrt(dx_f**2 + dy_f**2 + dz_f**2)
    sin_angle = np.where(dist_f > 0, dy_f / dist_f, 0)
    attack_angle = np.degrees(np.arcsin(np.clip(sin_angle, -1, 1)))
    pitch_rate = np.gradient(np.radians(attack_angle), dt)  # [rad/s], nose up > 0

    # ------------------------------------------------------------------
    # 5. Cubic splines for interpolation and root-finding
    # ------------------------------------------------------------------
    spline_ay = CubicSpline(t, ay, bc_type="natural")
    roots = spline_ay.solve(0.0)
    valid_roots = roots[(roots >= t[0]) & (roots <= t[-1])]

    if len(valid_roots) < 2:
        raise ValueError(f"Cannot find acceleration start/release in {filepath}")

    # Peak acceleration
    idx_max = np.argmax(ay)
    Tp = t[idx_max]
    a_max = ay[idx_max]

    # T1 = first root (start of acceleration)
    T1 = float(np.min(valid_roots))

    # T2 = last root after peak (release)
    roots_after_peak = valid_roots[valid_roots > Tp]
    if len(roots_after_peak) == 0:
        T2 = float(np.max(valid_roots))
    else:
        T2 = float(np.max(roots_after_peak))

    if T2 <= T1:
        raise ValueError(f"Invalid T1/T2 in {filepath}: T1={T1}, T2={T2}")

    # ------------------------------------------------------------------
    # 6. Fit acceleration model
    # ------------------------------------------------------------------
    model_params = fit_acceleration_model(t, ay, T1, Tp, T2, a_max)

    # ------------------------------------------------------------------
    # 7. Launch parameters at release
    # ------------------------------------------------------------------
    pos = np.column_stack([x, y, z])
    vel = np.column_stack([vx, vy, vz])

    launch = compute_launch_parameters(t, pos, vel, T2)

    # Attack angle at release
    spline_angle = CubicSpline(t, attack_angle, bc_type="natural")
    RA_A = float(spline_angle(T2))
    spline_pitch = CubicSpline(t, pitch_rate, bc_type="natural")
    pitch_rate_A = float(spline_pitch(T2))

    # ------------------------------------------------------------------
    # 8. Energy and power
    # ------------------------------------------------------------------
    spline_v = CubicSpline(t, speed, bc_type="natural")
    v_start = float(spline_v(T1))
    v_release = float(spline_v(T2))

    spline_y = CubicSpline(t, y, bc_type="natural")
    release_y = float(spline_y(T2))
    delta_height = release_y  # Legacy: D_Y = |yp(T2)| (T1 term commented out)

    dE_k, dE_h, total_work = compute_energy_transfer(
        mass, v_start, v_release, max(delta_height, 0), gravity)

    accel_duration = T2 - T1
    mean_power = total_work / max(accel_duration, 1e-6)

    spline_ax = CubicSpline(t, ax, bc_type="natural")
    spline_vx = CubicSpline(t, vx, bc_type="natural")
    spline_vy = CubicSpline(t, vy, bc_type="natural")
    spline_vz = CubicSpline(t, vz, bc_type="natural")
    t_dense = np.linspace(T1, T2, 500)
    P_t = (spline_ax(t_dense) * spline_vx(t_dense) +
           np.interp(t_dense, t, ay) * spline_vy(t_dense) +
           np.interp(t_dense, t, az) * spline_vz(t_dense))
    max_power = float(np.max(P_t)) * mass

    # ------------------------------------------------------------------
    # 9. Range estimation
    # ------------------------------------------------------------------
    # Legacy convention: use |vx| as forward speed (X may be inverted in mocap)
    forward_speed = abs(launch["vx"])
    vy0, vz0 = launch["vy"], launch["vz"]

    t_flight_simple = (vy0 + np.sqrt(vy0**2 + 2 * gravity * launch["height"])) / gravity
    range_simple = forward_speed * t_flight_simple

    # 6-DOF flight simulation range
    if use_6dof_range and launch["v0"] > 1.0:
        try:
            range_6dof = _simulate_6dof_range(
                launch, RA_A, pitch_rate_A, mass, gravity)
        except Exception:
            range_6dof = range_simple
    else:
        range_6dof = range_simple

    # ------------------------------------------------------------------
    # 10. Build result
    # ------------------------------------------------------------------
    return {
        "label": label,
        "T1": float(T1),
        "Tp": float(Tp),
        "T2": float(T2),
        "dt": float(accel_duration),
        "a0": model_params["a0"],
        "alpha": model_params["alpha"],
        "n": model_params["n"],
        "Ts": model_params["Ts"],
        "a_max": float(a_max),
        "dx": float(np.abs(np.interp(T2, t, x) - np.interp(T1, t, x))),
        "dy": float(np.abs(np.interp(T2, t, y))),
        "v0x": float(forward_speed), "v0y": float(vy0), "v0z": float(vz0),
        "v0": float(np.sqrt(forward_speed**2 + vy0**2 + vz0**2)),
        "v_start": float(v_start),
        "theta": float(launch["theta"]),
        "attack_angle": float(RA_A),
        "pitch_rate": float(pitch_rate_A),
        "release_height": float(launch["height"]),
        "dE_k": float(dE_k),
        "dE_h": float(dE_h),
        "total_work": float(total_work),
        "mean_power": float(mean_power),
        "max_power": float(max_power),
        "range_simple": float(range_simple),
        "range_6dof": float(range_6dof),
    }


def _simulate_6dof_range(launch, attack_angle_deg, pitch_rate,
                         mass, gravity):
    """
    Run 6-DOF flight simulation from release conditions.
    """
    shell = JavelinHollowShell(mens_competition_javelin())

    theta_rad = np.radians(launch["theta"])
    alpha_rad = np.radians(attack_angle_deg)

    # Orientation: javelin axis at (theta + attack_angle) from horizontal
    # Actually, attack angle = angle between javelin axis and velocity
    # So javelin axis = velocity direction rotated by attack angle
    axis_x = np.cos(theta_rad + alpha_rad)
    axis_y = np.sin(theta_rad + alpha_rad)

    forward_vx = abs(launch["vx"])
    javelin = Javelin.from_hollow_shell(
        shell=shell,
        position=[0, launch["height"], 0],
        velocity=[forward_vx, launch["vy"], launch["vz"]],
        orientation=[axis_x, axis_y, 0],
        angular_velocity_body=[0, pitch_rate, 0],
    )

    aero_func = make_aero_forces_func(
        javelin, DEFAULT_RHO, DEFAULT_AREA, use_men_coefficients=True)

    def rhs(t, y):
        return compute_state_derivative(
            t, y, javelin.mass, javelin.I_perp, javelin.I_parallel,
            gravity=gravity, aero_forces_func=aero_func,
        )

    state0 = extract_state_from_javelin(javelin)
    result = simulate_flight(rhs, state0, dt=0.001, t_max=15.0)

    return result["range"] if result["range"] is not None else 0.0


def process_all_csvs(directory, mass=DEFAULT_MASS, gravity=DEFAULT_G,
                     cp_offset=DEFAULT_CP_OFFSET, dt=DEFAULT_DT,
                     use_6dof_range=True):
    """
    Process all CSV files in a directory.

    Parameters
    ----------
    directory : str or Path
        Directory containing CSV files.
    mass, gravity, cp_offset, dt, use_6dof_range :
        Passed to process_csv.

    Returns
    -------
    pd.DataFrame
        Results for all processed files.
    """
    directory = Path(directory)
    csv_files = sorted(directory.glob("*.csv"))
    results = []

    for f in csv_files:
        try:
            res = process_csv(f, mass, gravity, cp_offset, dt, use_6dof_range)
            results.append(res)
            status = "OK"
        except Exception as e:
            results.append({"label": f.stem, "error": str(e)})
            status = f"ERR: {e}"

        print(f"  [{status}] {f.name}")

    return pd.DataFrame(results)
