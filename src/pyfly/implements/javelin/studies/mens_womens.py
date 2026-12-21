"""Men's vs women's javelin comparison: geometry parameters and flights.

Coefficient polynomials come from ``params.py``: the men's C_D/C_L follow
the Best et al. wind-tunnel data; the women's polynomials are the ones
cited in the article (design decision 12).  Each sex is optimized with its
own coefficients via ``maximize_range(..., drag_coeff_func=...,
lift_coeff_func=...)``.

``d_CP`` follows the sign convention of ``params.py``:
``d_CP = x_CP - x_COM`` with x measured from the tip toward the tail
(positive when the CP is aft of the COM); the CP is assumed at the
geometric centre L/2, so ``d_CP = length/2 - com_from_tip``.
"""

import numpy as np
import pandas as pd

from pyfly.implements.javelin.hollow_shell import JavelinHollowShell
from pyfly.implements.javelin.segments import (
    mens_competition_javelin,
    womens_competition_javelin,
)
from pyfly.implements.javelin import params
from pyfly.implements.javelin.flight import simulate_release, validate_flight
from pyfly.implements.javelin.range_optimizer import maximize_range

_DEFAULT_V0 = 30.0         # [m/s] article reference speed
_REF_THETA = 45.0          # [deg] shared reference case
_REF_ALPHA = 0.0           # [deg] shared reference case
_DEFAULT_DT = 0.002        # [s]
_DEFAULT_T_MAX = 10.0      # [s]

_SHELLS = {
    "men": mens_competition_javelin,
    "women": womens_competition_javelin,
}
_COEFFS = {
    "men": (params.drag_coefficient_men, params.lift_coefficient_men),
    "women": (params.drag_coefficient_women, params.lift_coefficient_women),
}


def _shell(sex):
    return JavelinHollowShell(_SHELLS[sex]())


def compare_parameters():
    """Geometry parameters of both competition javelins side by side.

    Returns
    -------
    pd.DataFrame with columns ``parameter``, ``mens``, ``womens``, ``unit``.
    """
    shells = {"mens": _shell("men"), "womens": _shell("women")}
    specs = [
        ("mass", "kg", lambda s: s.mass),
        ("length", "m", lambda s: s.length),
        ("x_com", "m", lambda s: s.com_from_tip),
        ("Ipar", "kg m^2", lambda s: s.I_parallel),
        ("Iperp", "kg m^2", lambda s: s.I_perp),
        ("d_CP", "m", lambda s: s.length / 2.0 - s.com_from_tip),
    ]
    rows = [
        {
            "parameter": name,
            "mens": float(fn(shells["mens"])),
            "womens": float(fn(shells["womens"])),
            "unit": unit,
        }
        for name, unit, fn in specs
    ]
    return pd.DataFrame(rows)


def _flight_row(sex, case, v0, theta, alpha, shell):
    cd, cl = _COEFFS[sex]
    res = simulate_release(
        v0, theta, alpha,
        shell=shell, drag_coeff_func=cd, lift_coeff_func=cl,
        dt=_DEFAULT_DT, t_max=_DEFAULT_T_MAX, ground_reference="tip",
    )
    valid, _reasons = validate_flight(res)
    tip = res.get("tip_distance")
    amax = res.get("alpha_max_deg")
    return {
        "sex": sex,
        "case": case,
        "theta_deg": float(theta),
        "alpha_deg": float(alpha),
        "tip_range_m": float(tip) if tip is not None else np.nan,
        "alpha_max_deg": float(amax) if amax is not None else np.nan,
        "valid": bool(valid),
    }


def compare_flights(v0=_DEFAULT_V0):
    """Optimize each sex on its own grid, plus the shared reference case.

    Rows: for each sex the optimum (``case="optimum"``, 5 deg grid via
    ``maximize_range`` with that sex's coefficients) and the shared
    reference release 45 deg / 0 deg (``case="reference"``) evaluated with
    that sex's shell and coefficients.

    Returns
    -------
    pd.DataFrame with columns ``sex``, ``case``, ``theta_deg``,
    ``alpha_deg``, ``tip_range_m``, ``alpha_max_deg``, ``valid``.
    """
    rows = []
    for sex in ("men", "women"):
        shell = _shell(sex)
        cd, cl = _COEFFS[sex]
        opt = maximize_range(
            v0, shell=shell,
            grid_theta_step=5.0, grid_alpha_step=5.0,
            drag_coeff_func=cd, lift_coeff_func=cl,
        )
        rows.append(_flight_row(
            sex, "optimum", v0, opt["theta_opt"], opt["alpha_opt"], shell,
        ))
        rows.append(_flight_row(
            sex, "reference", v0, _REF_THETA, _REF_ALPHA, shell,
        ))
    return pd.DataFrame(rows)
