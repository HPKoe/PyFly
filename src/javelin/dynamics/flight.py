"""
High-level flight simulation and validation for the javelin model.

Provides :func:`simulate_release` (single-throw entry point) and
:func:`validate_flight` (post-flight validity check).
"""

import numpy as np
from scipy.spatial.transform import Rotation as R

from javelin.physics import params
from javelin.physics.conventions import FWD, UP, LAT, QX, QY, QZ, QW
from javelin.physics.javelin_class import Javelin
from javelin.physics.aerodynamics import compute_aero_force, aero_force_moment
from javelin.dynamics.equations_6dof import (
    compute_state_derivative,
    make_aero_forces_func,
    extract_state_from_javelin,
)
from javelin.dynamics.integrator import simulate_flight as _integrate


# ---------------------------------------------------------------------------
# Simulation entry point
# ---------------------------------------------------------------------------

_GROUND_REFERENCES = ("tip", "com", "none")


def _make_javelin(v0, theta_deg, alpha_deg, release_height,
                  orientation=None, omega_axial=0.0, omega_pitch=0.0,
                  shell=None):
    """
    Build a Javelin from release parameters.

    The release angle ``theta`` is the elevation of the **velocity** vector.
    The attack angle ``alpha`` is the signed pitch AoA: the body axis lies
    at ``theta + alpha`` in the vertical plane.  No lateral component.

    Parameters
    ----------
    v0 : float
        Release speed [m/s].
    theta_deg : float
        Velocity elevation [degrees].
    alpha_deg : float
        Signed pitch angle of attack [degrees] (nose above velocity = positive).
    release_height : float
        Height of the COM at release [m].
    orientation : array_like, shape (3,), optional
        Explicit world-frame body-axis unit vector.  When given, ``alpha_deg``
        is ignored.
    omega_axial : float
        Spin about the longitudinal axis [rad/s], positive = right-hand rule
        about the body z axis (positive produces positive roll moment from
        the perspective of the thrower).
    omega_pitch : float
        Pitch rate at release [rad/s], positive = nose rising.
    shell : JavelinHollowShell, optional
        Defaults to the men's competition javelin.

    Returns
    -------
    Javelin
    """
    from javelin.geometry.segments import mens_competition_javelin
    from javelin.geometry.hollow_shell import JavelinHollowShell

    if shell is None:
        shell = JavelinHollowShell(mens_competition_javelin())

    theta = np.radians(theta_deg)
    vx = v0 * np.cos(theta)
    vy = v0 * np.sin(theta)

    if orientation is not None:
        axis = np.asarray(orientation, dtype=float).reshape(3)
        axis = axis / np.linalg.norm(axis)
    else:
        alpha = np.radians(alpha_deg)
        attitude = theta + alpha
        axis = np.array([np.cos(attitude), np.sin(attitude), 0.0])

    jav = Javelin.from_hollow_shell(
        shell=shell,
        position=[0.0, release_height, 0.0],
        velocity=[vx, vy, 0.0],
        orientation=axis.tolist(),
    )
    # Nose-up rotation is a positive rotation about the horizontal axis to the
    # right of the javelin (+Z for a throw without sideways angle).
    right = np.cross(axis, [0.0, 1.0, 0.0])
    norm = np.linalg.norm(right)
    right = right / norm if norm > 1e-12 else np.array([0.0, 0.0, 1.0])
    jav.angular_velocity_body = (
        jav.world_to_body(omega_pitch * right) + np.array([0.0, 0.0, omega_axial]))
    return jav


def alpha_history_deg(y, wind=None):
    """
    Total angle of attack for every state of a trajectory [degrees].

    This is the angle between the body axis and the velocity relative to the
    air, i.e. the wind is subtracted from the ground velocity.

    Parameters
    ----------
    y : ndarray, shape (N, 13)
        States, quaternion scalar-last.
    wind : array_like, shape (3,), optional
        Wind velocity in world coordinates [m/s].

    Returns
    -------
    ndarray, shape (N,)
        Zero wherever the air speed vanishes.
    """
    y = np.atleast_2d(y)
    v_air = y[:, 3:6] if wind is None else y[:, 3:6] - np.asarray(wind, dtype=float)
    speed = np.linalg.norm(v_air, axis=1)
    z_b = R.from_quat(y[:, 6:10]).as_matrix()[:, :, 2]
    moving = speed > 1e-12
    alpha = np.zeros(len(y))
    cos_a = np.einsum("ij,ij->i", z_b[moving], v_air[moving]) / speed[moving]
    alpha[moving] = np.degrees(np.arccos(np.clip(cos_a, -1.0, 1.0)))
    return alpha


def simulate_release(v0, theta_deg, alpha_deg, release_height=None,
                     orientation=None, omega_axial=0.0, omega_pitch=0.0,
                     wind_velocity=None,
                     drag_coeff_func=None, lift_coeff_func=None,
                     dt=0.001, t_max=10.0,
                     ground_reference="tip", gravity=None,
                     shell=None):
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
        Override coefficient functions.
    dt : float
        Time step for the RK4 integrator [s].
    t_max : float
        Maximum simulation time [s].
    ground_reference : str
        ``"tip"`` (default) for geometry-aware ground contact of tip or tail;
        ``"com"`` for COM-height-only (ballistic approximation);
        ``"none"`` for free flight up to ``t_max``.  Without a landing there
        are no impact values and the flight is flagged as out of validity.
    shell : JavelinHollowShell, optional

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
    if wind_velocity is None:
        wind = None
    else:
        wind = np.asarray(wind_velocity, dtype=float).reshape(3)
    if gravity is None:
        gravity = params.GRAVITY

    jav = _make_javelin(v0, theta_deg, alpha_deg, release_height,
                        orientation=orientation, omega_axial=omega_axial,
                        omega_pitch=omega_pitch, shell=shell)

    aero = make_aero_forces_func(
        jav, params.RHO_AIR, params.REFERENCE_AREA,
        drag_coeff_func=drag_coeff_func,
        lift_coeff_func=lift_coeff_func,
        wind_velocity=wind,
    )

    def rhs(t, y):
        return compute_state_derivative(
            t, y, jav.mass, jav.I_perp, jav.I_parallel,
            gravity=gravity, aero_forces_func=aero,
        )

    state0 = extract_state_from_javelin(jav)

    # Unpack basic results (initial placeholder)
    out = {
        "success": False,
        "t": None,
        "y": None,
        "impact_state": None,
        "impact_time": None,
        "impact_attitude_deg": None,
        "tip_distance": None,
        "range_com_x": None,
        "tip_first": None,
        "alpha_max_deg": None,
        "out_of_validity": False,
        "out_of_validity_reasons": [],
    }

    if ground_reference == "none":
        # Run to completion without ground impact detection.
        from javelin.dynamics.integrator import integrate_rk4 as _rk4
        t_out, y_out = _rk4(rhs, (0.0, t_max), state0, dt)
        out.update({
            "success": True,
            "t": t_out,
            "y": y_out,
        })
        out["alpha_max_deg"] = float(np.max(alpha_history_deg(y_out, wind)))
        out["out_of_validity"] = True
        out["out_of_validity_reasons"] = ["no landing simulated"]
        return out

    if ground_reference == "tip":
        geom_kw = {"com_from_tip": jav.com_from_front, "length": jav.length}
    else:
        geom_kw = {}
    result = _integrate(rhs, state0, dt=dt, t_max=t_max, method="rk4", **geom_kw)

    # Unpack basic results from the integrator.
    out.update({
        "success": result["success"],
        "t": result["t"],
        "y": result["y"],
        "impact_state": result.get("impact_state"),
        "impact_time": result.get("impact_time"),
    })

    if not result["success"] or result["impact_state"] is None:
        return out

    y_impact = result["impact_state"]
    q_impact = y_impact[6:10]
    rot = R.from_quat(q_impact)
    z_b = rot.as_matrix()[:, 2]

    # Range: COM x coordinate
    out["range_com_x"] = float(y_impact[FWD])

    r_tip = y_impact[0:3] + jav.com_from_front * z_b
    r_tail = y_impact[0:3] - (jav.length - jav.com_from_front) * z_b
    z_tip = r_tip[UP]
    z_tail = r_tail[UP]

    out["tip_first"] = bool(z_tip <= z_tail)

    # Attitude at impact: elevation of the body axis (negative = nose down)
    out["impact_attitude_deg"] = float(
        np.degrees(np.arcsin(np.clip(z_b[UP], -1.0, 1.0))))

    # Tip distance: horizontal distance from origin to tip contact point.
    # With "com" the tip is already below ground when the flight ends.
    if ground_reference == "tip":
        out["tip_distance"] = float(np.hypot(r_tip[FWD], r_tip[LAT]))

    # Largest angle of attack during the flight
    out["alpha_max_deg"] = float(np.max(alpha_history_deg(result["y"], wind)))

    # Validity check
    ok, reasons = validate_flight(out, result)
    out["out_of_validity"] = not ok
    out["out_of_validity_reasons"] = reasons

    return out


# ---------------------------------------------------------------------------
# Flight validation
# ---------------------------------------------------------------------------

_MAX_ALPHA = 90.0        # maximum allowable total AoA [degrees]


def validate_flight(result, raw_result=None):
    """
    Check whether a ``simulate_release`` result represents a valid javelin throw.

    A flight is **valid** when all of these hold::

        1. Total angle of attack never exceeds ``_MAX_ALPHA`` (currently 90°).
        2. The javelin lands tip-first.
        3. No NaN or inf in the trajectory.
        4. ``alpha_max_deg`` is defined.

    Parameters
    ----------
    result : dict
        Return value of :func:`simulate_release`.
    raw_result : dict, optional
        The raw integrator result (with ``y`` and ``t`` arrays), if the
        caller has it.  Otherwise ``result["y"]`` is used.

    Returns
    -------
    ok : bool
    reasons : list of str
    """
    reasons = []

    if not result.get("success", False):
        reasons.append("simulation did not succeed")
        return False, reasons

    if raw_result is not None and raw_result.get("y") is not None:
        y_all = raw_result["y"]
    elif result.get("y") is not None:
        y_all = result["y"]
    else:
        reasons.append("no trajectory data")
        return False, reasons

    # Check for NaN / inf
    if np.any(np.isnan(y_all)) or np.any(np.isinf(y_all)):
        reasons.append("NaN or inf in trajectory")
        return False, reasons

    # Max alpha from the precomputed value
    alpha_max = result.get("alpha_max_deg")
    if alpha_max is None or not np.isfinite(alpha_max):
        reasons.append("alpha_max is not defined")
    elif alpha_max > _MAX_ALPHA:
        reasons.append(f"alpha_max={alpha_max:.2f}° exceeds {_MAX_ALPHA}°")

    # Tip-first
    if result.get("tip_first") is None:
        reasons.append("no landing simulated")
    elif not result["tip_first"]:
        reasons.append("landing not tip-first")

    ok = len(reasons) == 0
    return ok, reasons