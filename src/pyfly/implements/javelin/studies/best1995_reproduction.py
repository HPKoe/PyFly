"""The release optimisation of Best, Bartlett & Sawyer (1995) repeated with PyFly.

Their conditions: release height 1.8 m, still air, a release speed that falls
with the release angle, V = V_N - 0.13 (theta - 35 deg) (their Eq. 2, after
Red & Zogaib 1977 and Viitasalo & Korjus 1988), and release angle, angle of
attack and pitch rate optimised together.  The four javelins of their Table 2
that PyFly has, A86 and N86 (men's shell) and A91 and A90 (women's shell), are
optimised at nominal speeds V_N of 23-32 m/s, once with pitch rate 0 and once
with the pitch rate optimised (grid of -20..20 deg/s, then a bounded search
of +-10 deg/s around the best).  ``data/best1995_optima.csv`` holds the values
read from their Figs. 9-12 for comparison.

This checks PyFly against Best's own simulation with the same data; it is not
an independent validation (see ``measured_throws``).
"""

import math

import pandas as pd
from scipy.optimize import minimize_scalar

from pyfly.implements.javelin.hollow_shell import JavelinHollowShell
from pyfly.implements.javelin.range_optimizer import maximize_range
from pyfly.implements.javelin.segments import mens_competition_javelin, womens_competition_javelin

RELEASE_HEIGHT = 1.8           # [m]
SPEED_PER_DEGREE = 0.13        # [m/s per deg], Best et al. (1995), Eq. 2
ALPHA_BOUNDS = (-25.0, 25.0)   # [deg]
PITCH_GRID = (-20.0, -10.0, 0.0, 10.0, 20.0)   # [deg/s]
PITCH_HALF_WIDTH = 10.0        # [deg/s]
PITCH_TOLERANCE = 0.5          # [deg/s]
MODELS = {"best1995_a86": "men", "best1995_n86": "men",
          "best1995_a91": "women", "best1995_a90": "women"}
SPEEDS = tuple(float(v) for v in range(23, 33))   # [m/s]


def _shell(sex):
    return JavelinHollowShell((mens_competition_javelin if sex == "men"
                               else womens_competition_javelin)())


def optimum(model, v_n, pitch_rate_deg_s):
    """Best (theta, alpha) at a fixed pitch rate [deg/s]."""
    return maximize_range(v_n, shell=_shell(MODELS[model]), model=model,
                          release_height=RELEASE_HEIGHT, speed_per_degree=SPEED_PER_DEGREE,
                          alpha_bounds=ALPHA_BOUNDS, omega_pitch=math.radians(pitch_rate_deg_s))


def _row(model, v_n, q, opt):
    return {"model": model, "v_n": v_n, "pitch_rate_deg_s": q,
            "theta_deg": opt["theta_opt"], "alpha_deg": opt["alpha_opt"],
            "release_speed": v_n - SPEED_PER_DEGREE * (opt["theta_opt"] - 35.0),
            "range_m": opt["range_opt"], "success": opt["success"]}


def case(model_speed):
    """Rows with pitch rate 0 and with the pitch rate optimised."""
    model, v_n = model_speed
    grid = {q: optimum(model, v_n, q) for q in PITCH_GRID}
    best = max(grid, key=lambda q: grid[q]["range_opt"])
    res = minimize_scalar(lambda q: -optimum(model, v_n, q)["range_opt"],
                          bounds=(best - PITCH_HALF_WIDTH, best + PITCH_HALF_WIDTH),
                          method="bounded", options={"xatol": PITCH_TOLERANCE})
    q_opt = float(res.x) if -res.fun > grid[best]["range_opt"] else best
    rows = [_row(model, v_n, 0.0, grid[0.0]), _row(model, v_n, q_opt, optimum(model, v_n, q_opt))]
    rows[0]["pitch_rate_optimised"], rows[1]["pitch_rate_optimised"] = False, True
    return rows


def run(map=map):
    cases = [(m, v) for m in MODELS for v in SPEEDS]
    return pd.DataFrame([r for rows in map(case, cases) for r in rows])
