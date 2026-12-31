"""Best release of the men's javelin with each aerodynamic model (TODO 1.11).

For every model the optimum at one release speed is searched twice: with a
fixed release speed, and with a speed that falls by 0.127 m/s per degree of
release angle (Red & Zogaib 1977, used by Hubbard & Alaways 1987).
"""

import pandas as pd

from pyfly.implements.javelin.flight import simulate_release
from pyfly.implements.javelin.range_optimizer import (
    RED_ZOGAIB_SPEED_PER_DEGREE, maximize_range, release_speed,
)

MODELS = ("gonzalez2019", "gonzalez2019_cfd", "hubbard1987", "blocken2024", "bestbartlett1988",
          "best1995_a86", "best1995_n86")
GRID_STEP = 5.0


def compare_models(v0=30.0, models=MODELS, map=map):
    """One row per model and speed relation.  ``map`` may be a parallel one."""
    cases = [(model, k) for model in models for k in (0.0, RED_ZOGAIB_SPEED_PER_DEGREE)]
    return pd.DataFrame(list(map(_case, [v0] * len(cases), *zip(*cases))))


def _case(v0, model, speed_per_degree):
    opt = maximize_range(v0, model=model, speed_per_degree=speed_per_degree,
                         grid_theta_step=GRID_STEP, grid_alpha_step=GRID_STEP)
    row = {"model": model, "speed_per_degree": speed_per_degree, "v0": v0,
           "theta_opt": opt["theta_opt"], "alpha_opt": opt["alpha_opt"],
           "release_speed": float("nan"), "tip_distance_m": float("nan"),
           "alpha_max_deg": float("nan"), "flight_time_s": float("nan"),
           "valid": False}
    if opt["success"]:
        speed = release_speed(v0, opt["theta_opt"], speed_per_degree)
        res = simulate_release(speed, opt["theta_opt"], opt["alpha_opt"],
                               model=model, dt=0.001)
        row.update(release_speed=speed, tip_distance_m=res["tip_distance"],
                   alpha_max_deg=res["alpha_max_deg"],
                   flight_time_s=res["impact_time"],
                   valid=not res["out_of_validity"])
    return row
