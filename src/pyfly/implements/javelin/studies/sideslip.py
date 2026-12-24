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

MODELS = ("hubbard1987", "bestbartlett1988")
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
