"""Wind study: optimal release per wind direction, and effect of spin and pitch rate.

Wind convention: :func:`pyfly.analysis.wind_symmetry.wind_velocity_from_direction`.
Every function takes ``model`` (aerodynamic model name; ``None`` = standard).
All flights go through :func:`pyfly.implements.javelin.flight.simulate_release`; ranges
are tip distances.
"""

import itertools

import numpy as np
import pandas as pd

from pyfly.analysis.wind_symmetry import (
    check_mirror_symmetry, wind_velocity_from_direction,
)
from pyfly.implements.javelin.flight import simulate_release
from pyfly.implements.javelin.range_optimizer import maximize_range
from pyfly.implements.javelin.params import V0

WIND_SPEED = 5.0        # [m/s]
GRID_STEP = 5.0         # [deg] starting grid of the optimizer
DT = 0.002              # [s] resolves the spins of this study (up to 50 rad/s)
OMEGA_AXIAL = np.arange(-50.0, 51.0, 10.0)      # [rad/s]
OMEGA_PITCH = np.arange(-2.0, 2.1, 0.5)         # [rad/s]


def still_air_reference(v0=V0, model=None):
    """Still-air optimum that all wind results are compared with."""
    return maximize_range(v0, grid_theta_step=GRID_STEP, grid_alpha_step=GRID_STEP,
                          model=model)


def wind_direction_row(phi, v_wind, ref, v0=V0, model=None):
    """Optimal release for one wind direction, relative to still air.

    Parameters
    ----------
    phi : float — wind direction [deg].
    v_wind : float — wind speed [m/s].
    ref : dict — result of :func:`still_air_reference`.

    Returns
    -------
    dict — one row of the wind sweep; ``valid`` is False without an optimum.
    """
    wind = wind_velocity_from_direction(phi, v_wind)
    opt = maximize_range(v0, wind_velocity=wind, model=model,
                         grid_theta_step=GRID_STEP, grid_alpha_step=GRID_STEP)
    drift, valid = np.nan, False
    if opt["success"]:
        res = simulate_release(v0, opt["theta_opt"], opt["alpha_opt"],
                               wind_velocity=wind, dt=DT, model=model)
        drift, valid = res["impact_state"][2], not res["out_of_validity"]
    return {
        "phi_deg": float(phi),
        "v_wind": v_wind,
        "theta_opt": opt["theta_opt"],
        "alpha_opt": opt["alpha_opt"],
        "gamma_opt": opt["theta_opt"] + opt["alpha_opt"],
        "range_opt": opt["range_opt"],
        "delta_range": opt["range_opt"] - ref["range_opt"],
        "delta_theta": opt["theta_opt"] - ref["theta_opt"],
        "delta_alpha": opt["alpha_opt"] - ref["alpha_opt"],
        "grid_range": opt["grid_range"],
        "success": opt["success"],
        "n_evaluations": opt["n_evaluations"],
        "ref_theta": ref["theta_opt"],
        "ref_alpha": ref["alpha_opt"],
        "ref_range": ref["range_opt"],
        "lateral_drift_z_m": drift,
        "valid": bool(valid),
    }


def angular_velocity_study(ref, v_wind=WIND_SPEED, v0=V0,
                           omega_axial=OMEGA_AXIAL, omega_pitch=OMEGA_PITCH,
                           model=None):
    """Tip distance of the still-air optimum for each spin and pitch rate.

    Every combination is flown in still air and in a 90 deg crosswind.
    """
    winds = {"still": np.zeros(3),
             "crosswind": wind_velocity_from_direction(90.0, v_wind)}
    rows = []
    for case, wa, wp in itertools.product(winds, omega_axial, omega_pitch):
        res = simulate_release(v0, ref["theta_opt"], ref["alpha_opt"],
                               omega_axial=wa, omega_pitch=wp,
                               wind_velocity=winds[case], dt=DT, model=model)
        rows.append({
            "wind_case": case,
            "omega_axial": wa,
            "omega_pitch": wp,
            "tip_distance_m": res["tip_distance"],
            "com_range_x_m": res["range_com_x"],
            "lateral_drift_z_m": res["impact_state"][2],
            "tip_first": res["tip_first"],
            "valid": not res["out_of_validity"],
        })
    return pd.DataFrame(rows)


def validation_checks(ref, v_wind=WIND_SPEED, v0=V0, model=None):
    """Physical and numerical checks of the study setup.

    Returns
    -------
    list of (name, passed, detail)
    """
    def fly(phi=None, spin=0.0, dt=DT):
        wind = None if phi is None else wind_velocity_from_direction(phi, v_wind)
        return simulate_release(v0, ref["theta_opt"], ref["alpha_opt"],
                                omega_axial=spin, wind_velocity=wind, dt=dt,
                                model=model)

    checks = []

    fine = fly(dt=0.001)["tip_distance"]
    checks.append(("optimum reproduced with a fine time step",
                   abs(fine - ref["range_opt"]) < 0.01,
                   f"{fine:.4f} m vs {ref['range_opt']:.4f} m"))

    head, tail = fly(0.0)["tip_distance"], fly(180.0)["tip_distance"]
    calm = fly()["tip_distance"]
    # Whether a headwind helps depends on the aerodynamic model; only the
    # opposite effect of head- and tailwind is general.
    checks.append(("headwind and tailwind change the range in opposite directions",
                   (head - calm) * (tail - calm) < 0,
                   f"headwind {head:.2f} m, still {calm:.2f} m, tailwind {tail:.2f} m"))
    drift = fly(90.0)["impact_state"][2]
    checks.append(("a wind towards +Z drifts the javelin to +Z", drift > 0.0,
                   f"drift {drift:+.2f} m"))

    rows = []
    for phi in (0.0, 30.0, 90.0, 180.0, 270.0, 330.0):
        res = fly(phi)
        rows.append({"phi_deg": phi, "range_opt": res["range_com_x"],
                     "lateral_drift_z_m": res["impact_state"][2]})
    failures = check_mirror_symmetry(pd.DataFrame(rows), tol=1e-6)
    checks.append(("mirrored wind gives the mirrored flight", not failures,
                   "; ".join(failures) or "within 1e-6 m"))

    a, b = fly(90.0, spin=50.0), fly(270.0, spin=-50.0)
    diff = abs(a["range_com_x"] - b["range_com_x"])
    checks.append(("mirrored wind and spin give the mirrored flight", diff < 1e-6,
                   f"difference {diff:.1e} m"))

    halved = fly(90.0, spin=50.0, dt=DT / 2)["tip_distance"]
    diff = abs(a["tip_distance"] - halved)
    checks.append(("the time step resolves the spin", diff < 1e-3,
                   f"halving it changes the range by {diff:.1e} m"))
    return checks
