"""Discus studies behind the files in results/discus.

Wind directions use the convention of :mod:`pyfly.core.wind`
(0° headwind, 90° blowing towards +Z, i.e. from the thrower's left).
Hildebrand et al. (2009) count from the tailwind: phi = 180° - gamma.
"""

from dataclasses import replace

import numpy as np
import pandas as pd

from pyfly.analysis.robustness import release_spread
from pyfly.core.environment import Environment
from pyfly.core.wind import wind_velocity_from_direction
from pyfly.implements.discus import WOMEN, best_release, discus, simulate_throw

SPEED = 25.0
AIR = Environment(air_density=1.23, gravity=9.81)
STARTS = 8
DT = 0.01
#: Seo et al. (2015): women's discus with their inertia, spinning at 7 rev/s.
SEO_WOMEN = replace(WOMEN, inertia_axial=0.0058,
                    inertia_transverse=1.92 * 0.0058 - 0.00813,
                    typical_spin=7 * 2 * np.pi)
CASES = {
    ("men", "hubbard2007"): discus("men", "hubbard2007"),
    ("women", "hubbard2007"): discus("women", "hubbard2007"),
    ("women", "seo2015"): discus("women", "seo2015", SEO_WOMEN),
}


def _row(sex, model, best, **extra):
    x = best.x if best.success else [np.nan] * 3
    return {"sex": sex, "model": model, **extra,
            "flight_angle_deg": x[0], "pitch_deg": x[1], "roll_deg": x[2],
            "distance_m": best.value, "n_optima": len(best.optima),
            "success": best.success}


def optimum(case, speed=SPEED):
    """Best release for one (sex, model) case in still air."""
    sex, model = case
    best = best_release(speed, sex=sex, implement=CASES[case], env=AIR,
                        n_starts=STARTS, dt=DT)
    return _row(sex, model, best, speed=speed)


def wind_direction(case, phi, wind_speed=5.0, speed=SPEED):
    """Best release in a wind from direction ``phi`` [deg]."""
    sex, model = case
    env = replace(AIR, wind=tuple(wind_velocity_from_direction(phi, wind_speed)))
    best = best_release(speed, sex=sex, implement=CASES[case], env=env,
                        n_starts=STARTS, dt=DT)
    return _row(sex, model, best, phi_deg=float(phi), wind_speed=wind_speed)


def spin(case, rate, speed=SPEED):
    """Best release at a given spin [rad/s]."""
    sex, model = case
    best = best_release(speed, sex=sex, spin=rate, implement=CASES[case], env=AIR,
                        n_starts=STARTS, dt=DT)
    return _row(sex, model, best, spin=float(rate))


def robustness(case, errors=(1.0, 1.0, 2.0), n=200, speed=SPEED):
    """Spread of the distance around the optimum for errors in flight angle,
    pitch and roll [deg]."""
    sex, model = case
    best = best_release(speed, sex=sex, implement=CASES[case], env=AIR,
                        n_starts=STARTS, dt=DT)

    def distance(x):
        res = simulate_throw(speed, *x, sex=sex, implement=CASES[case], env=AIR, dt=DT)
        return res["distance"] if res["valid"] else np.nan

    spread = release_spread(distance, best.x, errors, n=n)
    return {"sex": sex, "model": model, "error_flight_deg": errors[0],
            "error_pitch_deg": errors[1], "error_roll_deg": errors[2], **spread}


def run(map=map):
    """All discus tables.  ``map`` may be a parallel one."""
    cases = list(CASES)
    phis = np.arange(0.0, 360.0, 30.0)
    spins = [10.0, 25.0, 42.0, 60.0, 80.0]
    wind = [(c, p) for c in cases[:2] for p in phis]
    spun = [(c, s) for c in cases for s in spins]
    return {
        "optimum": pd.DataFrame(list(map(optimum, cases))),
        "wind_directions": pd.DataFrame(list(map(wind_direction, *zip(*wind)))),
        "spin": pd.DataFrame(list(map(spin, *zip(*spun)))),
        "robustness": pd.DataFrame(list(map(robustness, cases))),
    }
