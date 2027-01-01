"""Best release per wind direction for every men's javelin model.

The same search as the meta-model study (``meta_model.wind_case``: release
angle, angle of attack and yaw angle optimised together, 30 m/s, 5 m/s wind,
pitch rate 0) for each model on the PyFly men's javelin.  Directions
0-180 deg are computed; 180-360 deg is the mirror image (symmetric javelin).
The Chowdhury models are evaluated on the PyFly javelin as well, like in the
meta-model, so the plot compares the aerodynamic data, not the javelins.
"""

import numpy as np
import pandas as pd

from pyfly.implements.javelin.studies.meta_model import (
    DT, GRID_STEP, PHI_STEP, V0, WIND_SPEED, still_air_case, wind_case,
)

MODELS = ("best1995_a86", "best1995_n86", "bestbartlett1988", "blocken2024",
          "chowdhury2013_hart", "chowdhury2013_master", "chowdhury2013_airglider",
          "gonzalez2019", "hubbard1987", "meta")
OUTPUTS = ("tip_distance_m", "theta_opt", "alpha_opt", "attitude_deg", "sideslip_opt_deg")

__all__ = ["DT", "GRID_STEP", "MODELS", "OUTPUTS", "PHI_STEP", "V0", "WIND_SPEED",
           "mirror", "still_air", "wind_polar"]


def still_air(map=map, models=MODELS):
    df = pd.DataFrame(list(map(still_air_case, models)))
    return df.rename(columns={"variant": "model"})


def mirror(half):
    """Full circle from 0-180 deg: phi -> 360 - phi, yaw and sideways landing change sign."""
    other = half[(half["phi_deg"] > 0.0) & (half["phi_deg"] < 180.0)].copy()
    other["phi_deg"] = 360.0 - other["phi_deg"]
    other[["sideslip_opt_deg", "lateral_m"]] *= -1.0
    other["mirrored"] = True
    return (pd.concat([half.assign(mirrored=False), other])
            .sort_values(["model", "phi_deg"]).reset_index(drop=True))


def wind_polar(map=map, models=MODELS, phi_step=PHI_STEP, v_wind=WIND_SPEED):
    phis = np.arange(0.0, 180.0 + 1e-9, phi_step)
    cases = [(phi, m) for m in models for phi in phis]
    half = pd.DataFrame(list(map(wind_case, *zip(*cases), [v_wind] * len(cases))))
    return mirror(half.rename(columns={"variant": "model"}))
