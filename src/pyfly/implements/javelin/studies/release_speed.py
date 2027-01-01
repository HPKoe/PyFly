"""Optimal release angles as a function of release speed and height."""

import pandas as pd

from pyfly.implements.javelin.flight import simulate_release
from pyfly.implements.javelin.range_optimizer import maximize_range
from pyfly.implements.javelin.params import RELEASE_HEIGHT, V0

GRID_STEP = 5.0     # [deg] starting grid of the optimizer
DIAG_DT = 0.001     # [s] time step of the reported flight


def optimal_release(v0, release_height=RELEASE_HEIGHT):
    """Optimise one release and describe the resulting flight.

    Returns
    -------
    dict — one row of ``results/optimal_vs_v0.csv``.
    """
    opt = maximize_range(v0, release_height=release_height,
                         grid_theta_step=GRID_STEP, grid_alpha_step=GRID_STEP)
    res = simulate_release(v0, opt["theta_opt"], opt["alpha_opt"],
                           release_height=release_height, dt=DIAG_DT)
    return {
        "v0": v0,
        "release_height": release_height,
        "theta_opt": opt["theta_opt"],
        "alpha_pitch_opt": opt["alpha_opt"],
        "tip_distance_m": res["tip_distance"],
        "com_range_x_m": res["range_com_x"],
        "lateral_drift_z_m": res["impact_state"][2],
        "flight_time_s": res["impact_time"],
        "alpha_max_deg": res["alpha_max_deg"],
        "impact_attitude_deg": res["impact_attitude_deg"],
        "tip_first": res["tip_first"],
        "valid": not res["out_of_validity"],
        "n_evaluations": opt["n_evaluations"],
        "optimiser_success": opt["success"],
    }


def speed_sweep(speeds=range(24, 35), map=map):
    """One optimised row per release speed.  ``map`` may be a parallel one."""
    return pd.DataFrame(list(map(optimal_release, speeds)))


def height_sweep(v0=V0, heights=(1.8, 1.9, 2.0, 2.1, 2.2), map=map):
    """One optimised row per release height at fixed speed."""
    heights = list(heights)
    return pd.DataFrame(list(map(optimal_release, [v0] * len(heights), heights)))
