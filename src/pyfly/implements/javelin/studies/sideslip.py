"""Yaw (sideslip) angle at release (TODO L5).

Most throwers release the javelin turned slightly sideways against its flight
direction: 16 of 18 in Bartlett et al. (1996), elite -3.3 +- 3.1 deg, novices
about -9.6 deg.  For each model and axial spin the throw is repeated with a
fixed yaw angle, once with the still-air optimum (``mode="fixed"``) and once
with release angle and angle of attack optimised again (``"reoptimised"``).

The models have no Magnus force (no measured coefficient exists for the
javelin), so the yaw angle acts through the larger total angle of attack
only; the spin adds its gyroscopic coupling.  The sign convention of
:func:`~pyfly.implements.javelin.flight.release_state` is used: positive with
the nose to the right (+Z) of the flight direction.
"""

import numpy as np
import pandas as pd

from pyfly.implements.javelin.flight import simulate_release
from pyfly.implements.javelin.range_optimizer import maximize_range

MODELS = ("best1995_a86", "bestbartlett1988", "hubbard1987")
SIDESLIP_DEG = (-10.0, -8.0, -6.0, -4.0, -2.0, 0.0, 2.0, 4.0, 6.0, 8.0, 10.0)
SPIN = (0.0, 50.0)                   # [rad/s] axial spin
MODES = ("fixed", "reoptimised")
GRID_STEP = 5.0
DT = 0.002


def _optimum(model, v0, spin, sideslip):
    return maximize_range(v0, model=model, omega_axial=spin, sideslip_deg=sideslip,
                          grid_theta_step=GRID_STEP, grid_alpha_step=GRID_STEP)


def throw(model, spin, sideslip, theta, alpha, v0=30.0):
    """One throw: distance, sideways landing point of the centre of mass
    (+Z to the right) and angles."""
    res = simulate_release(v0, theta, alpha, model=model, omega_axial=spin,
                           sideslip_deg=sideslip,
                           dt=min(DT, 0.25 / max(abs(spin), 1e-12)))
    impact = res["impact_state"]
    valid = not res["out_of_validity"]
    beta, att = np.radians([sideslip, theta + alpha])
    incidence = np.degrees(np.arccos(np.clip(
        np.cos(np.radians(theta)) * np.cos(att) * np.cos(beta)
        + np.sin(np.radians(theta)) * np.sin(att), -1.0, 1.0)))
    return {"model": model, "spin_rad_s": spin, "sideslip_deg": sideslip,
            "theta": theta, "alpha": alpha, "release_incidence_deg": float(incidence),
            "tip_distance_m": res["tip_distance"] if valid else np.nan,
            "lateral_m": float(impact[2]) if impact is not None else np.nan,
            "alpha_max_deg": res["alpha_max_deg"], "valid": valid}


def _case(model, spin, mode, sideslip, v0, base):
    if mode == "fixed":
        theta, alpha = base
    else:
        opt = _optimum(model, v0, spin, sideslip)
        theta, alpha = opt["theta_opt"], opt["alpha_opt"]
    return {"mode": mode, **throw(model, spin, sideslip, theta, alpha, v0)}


def run(map=map, v0=30.0, models=MODELS, sideslips=SIDESLIP_DEG, spins=SPIN,
        modes=MODES):
    """One row per model, spin, mode and yaw angle; ``loss_m`` is the
    distance lost against a yaw angle of 0 in the same group."""
    bases = {(m, s): _optimum(m, v0, s, 0.0) for m in models for s in spins}
    cases = [(m, s, mode, b, v0, (bases[m, s]["theta_opt"], bases[m, s]["alpha_opt"]))
             for m in models for s in spins for mode in modes for b in sideslips]
    df = pd.DataFrame(list(map(_case, *zip(*cases))))
    straight = df[df["sideslip_deg"] == 0.0].set_index(["model", "spin_rad_s", "mode"])
    key = list(zip(df["model"], df["spin_rad_s"], df["mode"]))
    df["loss_m"] = [straight.loc[k, "tip_distance_m"] - d
                    for k, d in zip(key, df["tip_distance_m"])]
    return df


# ---------------------------------------------------------------------------
# Best yaw angle for every wind direction
# ---------------------------------------------------------------------------

WIND_SPEED = 5.0                     # [m/s]
SIDESLIP_BOUNDS = (-30.0, 30.0)      # [deg]


def flow_sideslip_deg(v0, theta, wind):
    """Direction of the javelin's velocity relative to the air at release,
    seen from above [deg], positive towards +Z."""
    t = np.radians(theta)
    return float(np.degrees(np.arctan2(-wind[2], v0 * np.cos(t) - wind[0])))


def wind_direction_optimum(phi, model, v_wind=WIND_SPEED, v0=30.0):
    """Best release angle, angle of attack and yaw angle for one wind direction.

    Release angle and angle of attack are searched first with the yaw angle
    0 (as in the wind study); then all three are refined together.  The
    second start for the yaw angle is the direction of the airflow, which a
    crosswind turns sideways.

    ``sideslip_deg`` is the yaw angle against the ground (the release
    parameter); ``air_sideslip_deg`` is the angle against the airflow at
    release (0 = javelin points along the relative airflow).
    """
    from scipy.optimize import minimize

    from pyfly.analysis.wind_symmetry import wind_velocity_from_direction

    wind = wind_velocity_from_direction(phi, v_wind)
    plane = maximize_range(v0, model=model, wind_velocity=wind,
                           grid_theta_step=GRID_STEP, grid_alpha_step=GRID_STEP)

    def distance(x, dt=0.005):
        res = simulate_release(v0, x[0], x[1], model=model, sideslip_deg=x[2],
                               wind_velocity=wind, dt=dt)
        return np.nan if res["out_of_validity"] else res["tip_distance"]

    def objective(x):
        d = distance(x)
        return 1e9 if not np.isfinite(d) else -d

    theta0, alpha0 = plane["theta_opt"], plane["alpha_opt"]
    bounds = [(5.0, 85.0), (-30.0, 30.0), SIDESLIP_BOUNDS]
    best = None
    for beta0 in (0.0, flow_sideslip_deg(v0, theta0, wind)):
        x0 = np.array([theta0, alpha0, beta0])
        simplex = np.vstack([x0, x0 + [0.5, 0, 0], x0 + [0, 0.5, 0], x0 + [0, 0, 2.0]])
        res = minimize(objective, x0, method="Nelder-Mead", bounds=bounds,
                       options={"initial_simplex": simplex, "xatol": 0.01,
                                "fatol": 1e-4, "maxiter": 400})
        if best is None or res.fun < best.fun:
            best = res
    theta, alpha, beta = (float(v) for v in best.x)
    res = simulate_release(v0, theta, alpha, model=model, sideslip_deg=beta,
                           wind_velocity=wind, dt=DT)
    straight = distance([theta0, alpha0, 0.0], dt=DT)
    flow = flow_sideslip_deg(v0, theta, wind)
    return {"model": model, "phi_deg": float(phi), "v_wind": v_wind,
            "theta_opt": theta, "alpha_opt": alpha, "sideslip_opt_deg": beta,
            "flow_sideslip_deg": flow, "air_sideslip_deg": beta - flow,
            "tip_distance_m": res["tip_distance"],
            "gain_vs_straight_m": res["tip_distance"] - straight,
            "theta_straight": theta0, "alpha_straight": alpha0,
            "lateral_m": float(res["impact_state"][2]),
            "alpha_max_deg": res["alpha_max_deg"],
            "valid": not res["out_of_validity"]}


def run_wind_directions(map=map, models=MODELS, phi_step=5.0, v_wind=WIND_SPEED):
    """One row per model and wind direction."""
    cases = [(phi, m) for m in models for phi in np.arange(0.0, 360.0, phi_step)]
    return pd.DataFrame(list(map(wind_direction_optimum, *zip(*cases),
                                 [v_wind] * len(cases))))
