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

import warnings

import numpy as np
import pandas as pd
from scipy.interpolate import CubicSpline
from pathlib import Path

from javelin.dynamics.acceleration import (
    fit_acceleration_model,
    compute_energy_transfer,
    compute_launch_parameters,
)
from javelin.dynamics.flight import simulate_release
from javelin.physics import params


DEFAULT_DT = 1.0 / 300.0
DEFAULT_G = params.GRAVITY
DEFAULT_MASS = params.MASS
FLIGHT_DT = 0.002          # [s] integration step of the flight simulation


def _validate_value(x):
    """Check if a value should be considered valid (not NaN, not zero)."""
    return not (np.isnan(x) or x == 0)


def process_csv(filepath, mass=DEFAULT_MASS, gravity=DEFAULT_G,
                dt=DEFAULT_DT, use_6dof_range=True):
    """
    Process a single athlete CSV file and compute launch metrics.

    Parameters
    ----------
    filepath : str or Path
        Path to the CSV file.
    mass : float
        Javelin mass [kg] for energy and power.  The simulated flight always
        uses the mass of the modelled javelin (``params.MASS``, the default).
    gravity : float
        Gravitational acceleration [m/s²]. Default ``params.GRAVITY``.
    dt : float
        Sampling interval [s]. Default 1/300.
    use_6dof_range : bool
        If True, simulate the flight.  Otherwise ``range_6dof`` is NaN.

    Returns
    -------
    dict
        Launch metrics.  ``axis_elevation`` is the javelin's angle above the
        horizontal at release [deg]; the angle of attack is
        ``axis_elevation - theta``.  ``axis_yaw`` is the sideways angle
        between javelin and flight direction, positive with the nose to the
        right [deg].  ``range_6dof`` is the tip distance of
        the simulated flight, NaN (with a warning) if it is not valid.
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

    # Turn the recording so that the throw goes towards +X with +Z to the right.
    # Assumes the usual right-handed capture frame (X, CG_JAVY, CG_JAVZ = up);
    # exchanging Y and
    # Z mirrors it, so exactly one of X and Z has to change sign.
    if x[-1] < x[0]:
        x, fx = -x, -fx
    else:
        z, fz = -z, -fz

    # ------------------------------------------------------------------
    # 3. Velocities and accelerations
    # ------------------------------------------------------------------
    vx = np.gradient(x, t)
    vy = np.gradient(y, t)
    vz = np.gradient(z, t)
    speed = np.sqrt(vx**2 + vy**2 + vz**2)

    ax = np.gradient(vx, t)
    ay = np.gradient(vy, t)
    az = np.gradient(vz, t)
    a_total = np.sqrt(ax**2 + ay**2 + az**2)

    # ------------------------------------------------------------------
    # 4. Elevation of the javelin axis (from front-tip and COM positions)
    # ------------------------------------------------------------------
    dx_f = fx - x
    dy_f = fy - y
    dz_f = fz - z
    dist_f = np.sqrt(dx_f**2 + dy_f**2 + dz_f**2)
    sin_angle = np.where(dist_f > 0, dy_f / dist_f, 0)
    axis_elevation = np.degrees(np.arcsin(np.clip(sin_angle, -1, 1)))
    pitch_rate = np.gradient(np.radians(axis_elevation), t)  # [rad/s], nose up > 0

    # Sideways angle between javelin and flight direction, seen from above;
    # positive when the nose points to the right (+Z) of the velocity.
    axis_yaw = np.degrees(np.arctan2(dz_f * vx - dx_f * vz, dx_f * vx + dz_f * vz))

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

    # T1 = last root before the peak (start of the acceleration that leads to
    # it).  The first root in the file would depend on where the recording starts.
    roots_before_peak = valid_roots[valid_roots < Tp]
    if len(roots_before_peak) == 0:
        raise ValueError(f"Cannot find acceleration start in {filepath}")
    T1 = float(np.max(roots_before_peak))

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

    # Axis elevation and pitch rate at release
    spline_angle = CubicSpline(t, axis_elevation, bc_type="natural")
    elevation_A = float(spline_angle(T2))
    yaw_A = float(CubicSpline(t, axis_yaw, bc_type="natural")(T2))
    spline_pitch = CubicSpline(t, pitch_rate, bc_type="natural")
    pitch_rate_A = float(spline_pitch(T2))

    # ------------------------------------------------------------------
    # 8. Energy and power
    # ------------------------------------------------------------------
    spline_v = CubicSpline(t, speed, bc_type="natural")
    v_start = float(spline_v(T1))
    v_release = float(spline_v(T2))

    spline_y = CubicSpline(t, y, bc_type="natural")
    delta_height = float(spline_y(T2) - spline_y(T1))   # rise during the throw

    dE_k, dE_h, total_work = compute_energy_transfer(
        mass, v_start, v_release, delta_height, gravity)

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
    forward_speed = launch["vx"]
    vy0, vz0 = launch["vy"], launch["vz"]

    t_flight_simple = (vy0 + np.sqrt(vy0**2 + 2 * gravity * launch["height"])) / gravity
    range_simple = forward_speed * t_flight_simple

    # ------------------------------------------------------------------
    # 10. Build result
    # ------------------------------------------------------------------
    result = {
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
        "dy": float(np.abs(np.interp(T2, t, y) - np.interp(T1, t, y))),
        "v0x": float(forward_speed), "v0y": float(vy0), "v0z": float(vz0),
        "v0": float(np.sqrt(forward_speed**2 + vy0**2 + vz0**2)),
        "v_start": float(v_start),
        "theta": float(launch["theta"]),
        "axis_elevation": float(elevation_A),
        "axis_yaw": yaw_A,
        "pitch_rate": float(pitch_rate_A),
        "release_height": float(launch["height"]),
        "dE_k": float(dE_k),
        "dE_h": float(dE_h),
        "total_work": float(total_work),
        "mean_power": float(mean_power),
        "max_power": float(max_power),
        "range_simple": float(range_simple),
        "range_6dof": float("nan"),
    }
    if use_6dof_range:
        flight = simulate_launch(result, gravity=gravity)
        if flight["out_of_validity"] or not flight["success"]:
            reasons = "; ".join(flight["out_of_validity_reasons"]) or "no landing"
            warnings.warn(f"{label}: no valid 6-DOF flight ({reasons})")
        else:
            result["range_6dof"] = flight["tip_distance"]
    return result


def simulate_launch(launch, shell=None, gravity=DEFAULT_G, dt=FLIGHT_DT):
    """
    Simulate the flight of a processed throw.

    The X axis is the horizontal direction of the release velocity.  Yaw rate
    and spin are not measured and taken as zero.

    Parameters
    ----------
    launch : dict
        Output of :func:`process_csv`.
    shell : JavelinHollowShell, optional
        Defaults to the men's competition javelin.
    gravity, dt : float

    Returns
    -------
    dict
        Result of :func:`javelin.dynamics.flight.simulate_release`.
    """
    theta = float(launch["theta"])
    gamma = np.radians(float(launch["axis_elevation"]))
    yaw = np.radians(float(launch["axis_yaw"]))
    return simulate_release(
        float(launch["v0"]), theta,
        float(launch["axis_elevation"]) - theta,
        orientation=[np.cos(gamma) * np.cos(yaw), np.sin(gamma),
                     np.cos(gamma) * np.sin(yaw)],
        release_height=float(launch["release_height"]),
        omega_pitch=float(launch["pitch_rate"]),
        dt=dt, gravity=gravity, shell=shell,
    )


def process_all_csvs(directory, mass=DEFAULT_MASS, gravity=DEFAULT_G,
                     dt=DEFAULT_DT, use_6dof_range=True):
    """
    Process all CSV files in a directory.

    Parameters
    ----------
    directory : str or Path
        Directory containing CSV files.
    mass, gravity, dt, use_6dof_range :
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
            res = process_csv(f, mass, gravity, dt, use_6dof_range)
            results.append(res)
            status = "OK"
        except Exception as e:
            results.append({"label": f.stem, "error": str(e)})
            status = f"ERR: {e}"

        print(f"  [{status}] {f.name}")

    return pd.DataFrame(results)
