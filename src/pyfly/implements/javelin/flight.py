"""Javelin throws: release conditions, landing rule and measured distance.

:func:`simulate_release` is the entry point for one throw.  The flight itself
is calculated by :func:`pyfly.core.flight.fly`.
"""

from dataclasses import replace

import numpy as np

from pyfly.core.conventions import FWD, LAT, UP
from pyfly.core.environment import Environment
from pyfly.core.flight import alpha_history, body_axis, fly, make_state
from pyfly.core.implement import Implement
from pyfly.implements.javelin import params
from pyfly.implements.javelin.aerodynamics import make_pitch_damping
from pyfly.implements.javelin.models import DEFAULT_MODEL, build_model

_GROUND_REFERENCES = ("tip", "com", "none")


#: Model whose coefficients custom coefficient functions replace (reference area
#: ``params.REFERENCE_AREA``): used when coefficient functions are given.
COEFFICIENT_MODEL = "gonzalez2019"


def javelin(shell=None, model=None, drag_coeff_func=None,
            lift_coeff_func=None, pitch_damping=False):
    """Describe a javelin for the general simulator.

    Parameters
    ----------
    shell : JavelinHollowShell, optional — default: men's competition javelin.
    model : str, optional — aerodynamic model, see
        :mod:`pyfly.implements.javelin.models`; default ``DEFAULT_MODEL``, or
        ``"gonzalez2019"`` when coefficient functions are given.
    drag_coeff_func, lift_coeff_func : callable, optional — replace the
        dimensionless coefficients of a model with a reference area (not of
        the dimensional models such as ``hubbard1987``).
    pitch_damping : bool — add the crossflow estimate of the moment that
        opposes pitching, see :func:`aerodynamics.make_pitch_damping`.

    Returns
    -------
    Implement
    """
    shell = shell or params.DEFAULT_SHELL
    custom = drag_coeff_func is not None or lift_coeff_func is not None
    if model is None:
        model = COEFFICIENT_MODEL if custom else DEFAULT_MODEL
    aero = build_model(model, shell)
    if custom and aero.moment is not None:
        raise ValueError(f"model {model!r} has its own moment; coefficient "
                         f"functions need a model such as {COEFFICIENT_MODEL!r}")
    if drag_coeff_func is not None:
        aero = replace(aero, drag=drag_coeff_func)
    if lift_coeff_func is not None:
        aero = replace(aero, lift=lift_coeff_func)
    if pitch_damping:
        aero = replace(aero, damping=make_pitch_damping(shell))
    tip, tail = shell.com_from_tip, shell.length - shell.com_from_tip

    def lowest_point(axis_up):
        return min(tip * axis_up, -tail * axis_up)

    def check_landing(state):
        return [] if body_axis(state)[UP] <= 0 else ["landing not tip-first"]

    def measure(state):
        contact = state[:3] + tip * body_axis(state)
        return float(np.hypot(contact[FWD], contact[LAT]))

    return Implement("javelin", shell.mass, shell.I_parallel, shell.I_perp, aero,
                     lowest_point, check_landing, measure)


def release_state(v0, theta_deg, alpha_deg, release_height=params.RELEASE_HEIGHT,
                  orientation=None, omega_axial=0.0, omega_pitch=0.0,
                  sideslip_deg=0.0):
    """State vector of a javelin at release.

    ``theta`` is the elevation of the velocity.  The javelin points
    ``theta + alpha`` upwards in the same vertical plane, unless
    ``orientation`` gives its direction.  ``sideslip_deg`` then turns it about
    the vertical, positive with the nose to the right (+Z) of the flight
    direction.  ``omega_pitch`` turns the nose up.
    """
    if orientation is not None and sideslip_deg:
        raise ValueError("give either orientation or sideslip_deg")
    theta, attitude, beta = np.radians([theta_deg, theta_deg + alpha_deg, sideslip_deg])
    velocity = [v0 * np.cos(theta), v0 * np.sin(theta), 0.0]
    if orientation is None:
        axis = np.array([np.cos(attitude) * np.cos(beta), np.sin(attitude),
                         np.cos(attitude) * np.sin(beta)])
    else:
        axis = np.asarray(orientation, dtype=float).reshape(3)
        axis = axis / np.linalg.norm(axis)
    # Nose-up is a positive rotation about the horizontal axis to the right.
    right = np.cross(axis, [0.0, 1.0, 0.0])
    norm = np.linalg.norm(right)
    right = right / norm if norm > 1e-12 else np.array([0.0, 0.0, 1.0])
    return make_state([0.0, release_height, 0.0], velocity, axis,
                      omega_world=omega_pitch * right, spin=omega_axial)


def alpha_history_deg(y, wind=None):
    """Angle between javelin axis and airflow for every state [degrees]."""
    return alpha_history(y, (0.0, 0.0, 0.0) if wind is None else wind)


def simulate_release(v0, theta_deg, alpha_deg, release_height=None,
                     orientation=None, omega_axial=0.0, omega_pitch=0.0,
                     wind_velocity=None,
                     drag_coeff_func=None, lift_coeff_func=None,
                     dt=0.001, t_max=10.0,
                     ground_reference="tip", gravity=None,
                     shell=None, air_density=None, model=None,
                     method="rk4", pitch_damping=False, sideslip_deg=0.0):
    """
    Simulate one javelin throw from release to ground impact.

    Parameters
    ----------
    v0 : float
        Release speed [m/s].
    theta_deg : float
        Velocity elevation [degrees].
    alpha_deg : float
        Signed pitch angle of attack [degrees].
    release_height : float, optional
        Height of the COM at release [m].  Defaults to ``params.RELEASE_HEIGHT``.
    orientation : array_like, shape (3,), optional
        Explicit world-frame body-axis unit vector.  Overrides ``alpha_deg``.
    omega_axial : float
        Spin about the javelin axis [rad/s].
    omega_pitch : float
        Pitch rate at release [rad/s], positive = nose rising.
    wind_velocity : array_like, shape (3,), optional
        Wind velocity in world coordinates [m/s].
    drag_coeff_func, lift_coeff_func : callable, optional
        Replace the coefficient functions of the model.
    dt : float
        Time step for the RK4 integrator [s].
    t_max : float
        Maximum simulation time [s].
    ground_reference : str
        ``"tip"`` (default) for geometry-aware ground contact of tip or tail;
        ``"com"`` for COM-height-only (ballistic approximation);
        ``"none"`` for free flight up to ``t_max``.  Without a landing there
        are no impact values and the flight is flagged as out of validity.
    gravity : float, optional
        [m/s²]
    shell : JavelinHollowShell, optional
        Defaults to the men's competition javelin.
    air_density : float, optional
        [kg/m³], default ``params.RHO_AIR``.
    model : str
        Aerodynamic model, see :mod:`pyfly.implements.javelin.models`.
    method : str
        Solver, see :func:`pyfly.core.flight.fly`.
    pitch_damping : bool
        Add the estimated moment that opposes pitching (off by default).
    sideslip_deg : float
        Yaw (sideslip) angle at release [degrees]: the javelin is turned about
        the vertical, positive with the nose to the right (+Z) of the flight
        direction.  Not together with ``orientation``.

    Returns
    -------
    dict
        Keys::

            success : bool
            t : ndarray
            y : ndarray, shape (N, 13)
            impact_state : ndarray (13,) or None
            impact_time : float or None
            impact_attitude_deg : float or None
            tip_distance : float or None (only for ``ground_reference="tip"``)
            range_com_x : float or None
            tip_first : bool or None
            alpha_max_deg : float
            out_of_validity : bool
            out_of_validity_reasons : list[str]
    """
    if ground_reference not in _GROUND_REFERENCES:
        raise ValueError(
            f"ground_reference must be one of {_GROUND_REFERENCES}, "
            f"got {ground_reference!r}")
    if release_height is None:
        release_height = params.RELEASE_HEIGHT
    env = Environment(
        gravity=params.GRAVITY if gravity is None else gravity,
        air_density=params.RHO_AIR if air_density is None else air_density,
        wind=(0.0, 0.0, 0.0) if wind_velocity is None else tuple(
            np.asarray(wind_velocity, dtype=float).reshape(3)))
    thrown = javelin(shell, model, drag_coeff_func, lift_coeff_func, pitch_damping)
    if ground_reference == "com":
        thrown = replace(thrown, lowest_point=lambda axis_up: 0.0)

    flight = fly(thrown,
                 release_state(v0, theta_deg, alpha_deg, release_height,
                               orientation, omega_axial, omega_pitch,
                               sideslip_deg),
                 env, dt=dt, t_max=t_max, method=method,
                 detect_landing=ground_reference != "none")

    out = {
        "success": flight["success"],
        "t": flight["t"],
        "y": flight["y"],
        "impact_state": flight["impact_state"],
        "impact_time": flight["impact_time"],
        "impact_attitude_deg": None,
        "tip_distance": None,
        "range_com_x": None,
        "tip_first": None,
        "alpha_max_deg": flight["alpha_max_deg"],
        "alpha_limit_deg": min(_MAX_ALPHA, thrown.aero.valid_deg[1]),
    }
    if ground_reference == "none":
        out["success"] = bool(np.isfinite(flight["y"]).all())
    if flight["success"]:
        axis_up = float(np.clip(body_axis(flight["impact_state"])[UP], -1.0, 1.0))
        out["tip_first"] = axis_up <= 0.0
        out["impact_attitude_deg"] = float(np.degrees(np.arcsin(axis_up)))
        out["range_com_x"] = float(flight["impact_state"][FWD])
        # With "com" the tip is already below ground when the flight ends.
        if ground_reference == "tip":
            out["tip_distance"] = flight["distance"]

    ok, reasons = validate_flight(out)
    out["out_of_validity"] = not ok
    out["out_of_validity_reasons"] = reasons
    return out


# ---------------------------------------------------------------------------
# Flight validation
# ---------------------------------------------------------------------------

_MAX_ALPHA = 90.0        # maximum allowable total AoA [degrees]


def validate_flight(result):
    """
    Check whether a ``simulate_release`` result represents a valid javelin throw.

    A flight is **valid** when all of these hold::

        1. Total angle of attack never exceeds the end of the aerodynamic
           data (``alpha_limit_deg`` in the result: 33° for best1995_a86,
           30° for bestbartlett1988, 44.8° for hubbard1987),
           at most ``_MAX_ALPHA`` (90°).
        2. The javelin lands tip-first.
        3. No NaN or inf in the trajectory.
        4. ``alpha_max_deg`` is defined.

    Parameters
    ----------
    result : dict
        Return value of :func:`simulate_release`.

    Returns
    -------
    ok : bool
    reasons : list of str
    """
    reasons = []

    if not result.get("success", False):
        reasons.append("simulation did not succeed")
        return False, reasons

    y_all = result.get("y")
    if y_all is None:
        reasons.append("no trajectory data")
        return False, reasons

    # Check for NaN / inf
    if not np.isfinite(y_all).all():
        reasons.append("NaN or inf in trajectory")
        return False, reasons

    # Max alpha from the precomputed value
    alpha_max = result.get("alpha_max_deg")
    if alpha_max is None or not np.isfinite(alpha_max):
        reasons.append("alpha_max is not defined")
    else:
        limit = result.get("alpha_limit_deg", _MAX_ALPHA)
        if alpha_max > limit:
            reasons.append(f"alpha_max={alpha_max:.2f}° exceeds {limit:g}°, "
                           f"the end of the aerodynamic data")

    # Tip-first
    if result.get("tip_first") is None:
        reasons.append("no landing simulated")
    elif not result["tip_first"]:
        reasons.append("landing not tip-first")

    ok = len(reasons) == 0
    return ok, reasons