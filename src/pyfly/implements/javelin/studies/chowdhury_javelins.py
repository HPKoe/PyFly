"""The three commercial javelins of Chowdhury et al. (2013).

Each javelin flies with its own wind-tunnel data (``chowdhury2013_<name>``)
and its own centre of mass (Table 1 of the paper: 1.053-1.060 m from the
tip), once at a fixed release speed and once with the speed falling with the
release angle (Red & Zogaib).  The standard model on the same javelin is the
comparison.
"""

import pandas as pd

from pyfly.implements.javelin.flight import simulate_release
from pyfly.implements.javelin.models import CHOWDHURY_JAVELINS, DEFAULT_MODEL, chowdhury_shell
from pyfly.implements.javelin.range_optimizer import (
    RED_ZOGAIB_SPEED_PER_DEGREE, maximize_range, release_speed,
)

JAVELINS = tuple(CHOWDHURY_JAVELINS)
GRID_STEP = 5.0
DT = 0.001


def _case(javelin, model, speed_per_degree, v0=30.0):
    shell = chowdhury_shell(javelin)
    opt = maximize_range(v0, shell=shell, model=model, speed_per_degree=speed_per_degree,
                         grid_theta_step=GRID_STEP, grid_alpha_step=GRID_STEP)
    row = {"javelin": javelin, "model": model, "com_from_tip": shell.com_from_tip,
           "speed_per_degree": speed_per_degree, "v0": v0,
           "theta_opt": opt["theta_opt"], "alpha_opt": opt["alpha_opt"],
           "release_speed": float("nan"), "tip_distance_m": float("nan"),
           "alpha_max_deg": float("nan"), "flight_time_s": float("nan"), "valid": False}
    if opt["success"]:
        speed = release_speed(v0, opt["theta_opt"], speed_per_degree)
        res = simulate_release(speed, opt["theta_opt"], opt["alpha_opt"], shell=shell,
                               model=model, dt=DT)
        row.update(release_speed=speed, tip_distance_m=res["tip_distance"],
                   alpha_max_deg=res["alpha_max_deg"], flight_time_s=res["impact_time"],
                   valid=not res["out_of_validity"])
    return row


def run(map=map, v0=30.0):
    """One row per javelin, model (its own and the standard one) and speed relation."""
    cases = [(j, m, k) for j in JAVELINS
             for m in (f"chowdhury2013_{j}", DEFAULT_MODEL)
             for k in (0.0, RED_ZOGAIB_SPEED_PER_DEGREE)]
    return pd.DataFrame(list(map(_case, *zip(*cases), [v0] * len(cases))))
