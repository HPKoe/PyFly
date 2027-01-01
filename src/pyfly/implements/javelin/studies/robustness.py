"""How much the javelin distance spreads when the release is not hit exactly.

The throw is repeated around the optimum of each model with normally
distributed errors in release angle and angle of attack (TODO G4).
"""

import numpy as np
import pandas as pd

from pyfly.analysis.robustness import release_spread
from pyfly.implements.javelin.flight import simulate_release
from pyfly.implements.javelin.range_optimizer import maximize_range

MODELS = ("best1995_a86", "bestbartlett1988", "hubbard1987", "gonzalez2019")
ERRORS_DEG = ((1.0, 1.0), (2.0, 2.0))
N = 200
DT = 0.005


def spread(model, errors, v0=30.0, n=N, optimum=None):
    """One row: errors (release angle, angle of attack) [deg] around the optimum."""
    opt = optimum or maximize_range(v0, model=model, grid_theta_step=5.0,
                                    grid_alpha_step=5.0)

    def distance(x):
        res = simulate_release(v0, x[0], x[1], model=model, dt=DT)
        return np.nan if res["out_of_validity"] else res["tip_distance"]

    row = release_spread(distance, [opt["theta_opt"], opt["alpha_opt"]], errors, n=n)
    return {"model": model, "v0": v0, "theta_opt": opt["theta_opt"],
            "alpha_opt": opt["alpha_opt"], "error_theta_deg": errors[0],
            "error_alpha_deg": errors[1], **row}


def run(map=map, v0=30.0):
    cases = [(m, e) for m in MODELS for e in ERRORS_DEG]
    return pd.DataFrame(list(map(spread, *zip(*cases))))
