"""
Aerodynamic force and moment calculations for javelin flight.

Coordinate convention (see :mod:`javelin.physics.conventions`):
    X = FWD (horizontal throw direction)
    Y = UP  (vertical)
    Z = LAT (lateral right)
    Body z = longitudinal axis (COM → front tip)

The lift direction is defined inside the plane spanned by the relative
air velocity ``v_hat`` and the body axis ``z_b``::

    z_perp = z_b - (z_b · v_hat) v_hat
    e_L    = z_perp / ||z_perp||          (if ||z_perp|| > eps)
    F_L    = C_L(alpha) q e_L

Therefore a javelin whose nose points above the relative wind feels an
upward lift, and one pointing below feels a downward lift.  The lift has
no component perpendicular to the pitch plane.

Data sources for coefficient functions:
    Best et al. (1995) — "Optimal Javelin Release" — base coefficient shapes.
    Polynomial fits to wind tunnel data for men's and women's javelins.
    The functions drag_coefficient_men/lift_coefficient_men (and the women
    variants) are empirical polynomials in attack angle α [degrees].
"""

import numpy as np

from javelin.geometry.segments import mens_competition_javelin
from javelin.geometry.hollow_shell import JavelinHollowShell
from javelin.physics import params as _params
from javelin.physics.conventions import FWD, UP, LAT
from javelin.physics.transforms import orthonormal_basis_from_z


# ---------------------------------------------------------------------------
# Default reference parameters (single source: params.py)
# ---------------------------------------------------------------------------
_DEFAULT_SHELL = JavelinHollowShell(mens_competition_javelin())
DEFAULT_MASS = _params.MASS
DEFAULT_LENGTH = _params.LENGTH
DEFAULT_COM_FRONT = _params.COM_FROM_TIP
DEFAULT_I_PERP = _params.I_PERP
REFERENCE_AREA = _params.REFERENCE_AREA
DEFAULT_AREA = REFERENCE_AREA      # backward-compatible alias
DEFAULT_RHO = _params.RHO_AIR


# ---------------------------------------------------------------------------
# Coefficient functions
# ---------------------------------------------------------------------------
# These re-export from params.py for backward compatibility.
# New code should import directly from javelin.physics.params.

def drag_coefficient_men(alpha):
    """Drag coefficient C_D for men's javelin. Delegates to params."""
    return _params.drag_coefficient_men(alpha)

def lift_coefficient_men(alpha):
    """Lift coefficient C_L for men's javelin. Delegates to params."""
    return _params.lift_coefficient_men(alpha)

def drag_coefficient_women(alpha):
    """Drag coefficient C_D for women's javelin. Delegates to params."""
    return _params.drag_coefficient_women(alpha)

def lift_coefficient_women(alpha):
    """Lift coefficient C_L for women's javelin. Delegates to params."""
    return _params.lift_coefficient_women(alpha)


# ---------------------------------------------------------------------------
# Moment coefficient
# ---------------------------------------------------------------------------

def moment_coefficient_men(alpha):
    """
    Pitching moment coefficient C_M about COM for a men's javelin.

    Computed from CP offset relative to COM. CP is aft of COM (towards tail),
    so the offset is negative in body frame: d = COM - L/2.
    C_M = C_L * d / L.

    With CP aft of COM, a positive C_L produces a nose-down moment
    (negative C_M by the usual aeronautical convention).

    Parameters
    ----------
    alpha : float
        Attack angle [degrees].

    Returns
    -------
    C_M : float
        Pitching moment coefficient.
    """
    d = _params.COM_FROM_TIP - (_params.LENGTH / 2.0)  # negative
    C_L = lift_coefficient_men(alpha)
    return C_L * d / _params.LENGTH


def moment_coefficient_women(alpha):
    """
    Pitching moment coefficient C_M about COM for a women's javelin.
    """
    raise NotImplementedError("Women's moment coefficient not yet implemented")


# ---------------------------------------------------------------------------
# Aerodynamic state
# ---------------------------------------------------------------------------

def compute_aerodynamic_state(javelin, wind_velocity):
    """
    Compute aerodynamic state quantities: relative wind, AoA, dynamic pressure.

    Parameters
    ----------
    javelin : Javelin
        Javelin body with position, velocity, orientation.
    wind_velocity : array_like, shape (3,)
        Wind velocity in world coordinates [m/s].

    Returns
    -------
    state : dict with keys:
        v_air_world : ndarray (3,) — relative air velocity in world frame
        v_air_body : ndarray (3,) — relative air velocity in body frame
        speed : float — airspeed [m/s]
        alpha_total : float — total angle of attack [rad]
        alpha_deg : float — total AoA [degrees]
        q : float — dynamic pressure [Pa]
    """
    v_air = javelin.velocity - np.asarray(wind_velocity, dtype=float).reshape(3)
    speed = np.linalg.norm(v_air)
    if speed < 1e-12:
        return {
            "v_air_world": np.zeros(3),
            "v_air_body": np.zeros(3),
            "speed": 0.0,
            "alpha_total": 0.0,
            "alpha_deg": 0.0,
            "q": 0.0,
        }

    v_air_body = javelin.world_to_body(v_air)
    v_dir = v_air / speed
    orientation = javelin.orientation
    cos_alpha = np.clip(np.dot(orientation, v_dir), -1.0, 1.0)
    alpha_total = np.arccos(cos_alpha)

    return {
        "v_air_world": v_air,
        "v_air_body": v_air_body,
        "speed": speed,
        "alpha_total": alpha_total,
        "alpha_deg": np.degrees(alpha_total),
        "q": 0.5 * DEFAULT_RHO * speed**2,
    }


# ---------------------------------------------------------------------------
# Force and moment geometry
# ---------------------------------------------------------------------------

def compute_aero_force(v_hat, z_b, cd, cl, q):
    """
    Drag and lift vectors from the canonical aerodynamic geometry.

    Parameters
    ----------
    v_hat : array_like, shape (3,)
        Unit vector along the relative air velocity (world frame).
    z_b : array_like, shape (3,)
        Unit vector along the body axis, COM → front tip (world frame).
    cd, cl : float
        Drag and lift coefficients evaluated at the total AoA.
    q : float
        Dynamic pressure times reference area, ``0.5 rho V^2 A_ref`` [N].

    Returns
    -------
    f_drag : ndarray (3,)
        Drag force in world frame [N].
    f_lift : ndarray (3,)
        Lift force in world frame [N].

    Notes
    -----
    The lift is perpendicular to ``v_hat`` and lies in the plane of
    ``v_hat`` and ``z_b``.  It is exactly zero when that plane is
    degenerate (α = 0° or 180°), because the direction is undefined.
    """
    v_hat = np.asarray(v_hat, dtype=float).reshape(3)
    z_b = np.asarray(z_b, dtype=float).reshape(3)
    v_norm = np.linalg.norm(v_hat)
    z_norm = np.linalg.norm(z_b)
    if v_norm < 1e-15 or z_norm < 1e-15:
        return np.zeros(3), np.zeros(3)
    v_hat = v_hat / v_norm
    z_b = z_b / z_norm

    f_drag = -float(cd) * float(q) * v_hat

    z_perp = z_b - np.dot(z_b, v_hat) * v_hat
    z_perp_norm = np.linalg.norm(z_perp)
    if z_perp_norm > _params.LIFT_DIRECTION_EPS:
        e_lift = z_perp / z_perp_norm
        f_lift = float(cl) * float(q) * e_lift
    else:
        f_lift = np.zeros(3)

    return f_drag, f_lift


def aero_force_moment(v_hat, z_b, air_density, area,
                      cd_func, cl_func, cp_offset,
                      speed=1.0, body_matrix=None):
    """
    Full aerodynamic force (world) and moment (body) for one state.

    Parameters
    ----------
    v_hat : array_like, shape (3,)
        Unit vector along the relative air velocity (world frame).
    z_b : array_like, shape (3,)
        Unit vector along the body axis COM → front tip (world frame).
    air_density : float
        Air density [kg/m³].
    area : float
        Reference area [m²].
    cd_func, cl_func : callable
        Coefficient functions ``f(alpha_deg) -> float``.
    cp_offset : float
        Signed CP position along the body z axis; negative when the CP is
        aft of the COM.  The javelin uses
        ``cp_offset = COM_FROM_TIP - LENGTH/2``.
    speed : float, optional
        Airspeed [m/s].  ``v_hat`` must be a unit vector; this argument
        sets the dynamic pressure.  Defaults to 1.0 for pure geometry tests.
    body_matrix : array_like, shape (3, 3), optional
        Body-to-world rotation matrix.  When omitted, a canonical basis is
        built from ``z_b``.  The choice of roll about the body axis does not
        affect the physical force or the pitch/yaw moment of an
        axisymmetric body.

    Returns
    -------
    force_world : ndarray (3,)
    moment_body : ndarray (3,)
    info : dict
        ``alpha_total_deg``, ``cd``, ``cl``, ``q``, ``f_drag``, ``f_lift``,
        ``out_of_validity`` and ``lift_defined``.
    """
    v_hat = np.asarray(v_hat, dtype=float).reshape(3)
    z_b = np.asarray(z_b, dtype=float).reshape(3)
    v_norm = np.linalg.norm(v_hat)
    z_norm = np.linalg.norm(z_b)
    if v_norm < 1e-15 or z_norm < 1e-15:
        zeros = np.zeros(3)
        return zeros, zeros.copy(), {
            "alpha_total_deg": 0.0, "cd": 0.0, "cl": 0.0, "q": 0.0,
            "f_drag": zeros.copy(), "f_lift": zeros.copy(),
            "out_of_validity": False, "lift_defined": False,
        }
    v_hat = v_hat / v_norm
    z_b = z_b / z_norm

    cos_alpha = np.clip(np.dot(z_b, v_hat), -1.0, 1.0)
    alpha_total = float(np.arccos(cos_alpha))
    alpha_deg = float(np.degrees(alpha_total))

    q = 0.5 * float(air_density) * float(speed) ** 2 * float(area)
    cd = float(cd_func(alpha_deg))
    cl = float(cl_func(alpha_deg))

    f_drag, f_lift = compute_aero_force(v_hat, z_b, cd, cl, q)
    force_world = f_drag + f_lift

    if body_matrix is None:
        body_matrix = orthonormal_basis_from_z(z_b)
    else:
        body_matrix = np.asarray(body_matrix, dtype=float).reshape(3, 3)
    force_body = body_matrix.T @ force_world

    # M = r_cp × F with r_cp = (0, 0, cp_offset); negative when the CP is aft.
    d = float(cp_offset)
    moment_body = np.array([-d * force_body[1], d * force_body[0], 0.0])

    z_perp_norm = np.linalg.norm(z_b - np.dot(z_b, v_hat) * v_hat)
    info = {
        "alpha_total_deg": alpha_deg,
        "cd": cd,
        "cl": cl,
        "q": q,
        "f_drag": f_drag,
        "f_lift": f_lift,
        "out_of_validity": not _params.alpha_within_validity(alpha_deg),
        "lift_defined": bool(z_perp_norm > _params.LIFT_DIRECTION_EPS),
    }
    return force_world, moment_body, info


# ---------------------------------------------------------------------------
# Javelin-based convenience wrapper
# ---------------------------------------------------------------------------

def aerodynamic_forces_and_moments(javelin, wind_velocity, air_density=None,
                                   use_men_coefficients=True,
                                   reference_area=None):
    """
    Compute full 3D aerodynamic force (body frame) and moment (body frame).

    Parameters
    ----------
    javelin : Javelin
    wind_velocity : array_like, shape (3,)
    air_density : float, optional
        Defaults to DEFAULT_RHO (1.18 kg/m³).
    use_men_coefficients : bool
        True for men's coefficients, False for women's.
    reference_area : float, optional
        Defaults to ``params.REFERENCE_AREA``.

    Returns
    -------
    force_body : ndarray (3,)
    moment_body : ndarray (3,)
    """
    if air_density is None:
        air_density = DEFAULT_RHO
    if reference_area is None:
        reference_area = REFERENCE_AREA

    state = compute_aerodynamic_state(javelin, wind_velocity)
    speed = state["speed"]
    if speed < 1e-12:
        return np.zeros(3), np.zeros(3)

    if use_men_coefficients:
        cd_func = drag_coefficient_men
        cl_func = lift_coefficient_men
    else:
        cd_func = drag_coefficient_women
        cl_func = lift_coefficient_women

    cp_offset = javelin.com_from_front - javelin.length / 2.0
    f_world, m_body, _ = aero_force_moment(
        state["v_air_world"] / speed,
        javelin.orientation,
        air_density=air_density,
        area=reference_area,
        cd_func=cd_func,
        cl_func=cl_func,
        cp_offset=cp_offset,
        speed=speed,
        body_matrix=javelin.rotation.as_matrix(),
    )
    return javelin.world_to_body(f_world), m_body


# ---------------------------------------------------------------------------
# Legacy force model (as used in processCVSJ.py, acelM / acelF)
# ---------------------------------------------------------------------------

_HOR = np.array([1.0, 0.0, 0.0])
_VER = np.array([0.0, 1.0, 0.0])
_Z = np.array([0.0, 0.0, 1.0])


def _component_decomposition(vr):
    """Split relative velocity into horizontal and vertical components."""
    v_ver = vr[1] * _VER
    norm_v_ver = max(np.abs(vr[1]), 1.0)
    v_hor = vr - v_ver
    norm_v_hor = max(np.sqrt(v_hor[0]**2 + v_hor[2]**2), 1.0)
    return v_ver, norm_v_ver, v_hor, norm_v_hor


def acceleration_from_aerodynamics_legacy(
    m, g, I_perp, cp_offset, area, rho, alpha, wind_velocity, com_velocity,
    use_men=True
):
    """
    Legacy acceleration model from acelM / acelF in processCVSJ.py.

    Parameters
    ----------
    m : float — mass [kg]
    g : float — gravity [m/s²]
    I_perp : float — transverse inertia [kg·m²]
    cp_offset : float — CP-COM offset along body axis [m]
    area : float — reference area [m²]
    rho : float — air density [kg/m³]
    alpha : float — attack angle [degrees]
    wind_velocity : ndarray (3,) — wind [m/s]
    com_velocity : ndarray (3,) — COM velocity [m/s]
    use_men : bool — men's or women's coefficients

    Returns
    -------
    acm : ndarray (3,) — COM acceleration [m/s²]
    angular_accel : float — angular acceleration about Z [deg/s²]
    """
    alphax = np.radians(alpha)
    vr = np.asarray(com_velocity) - np.asarray(wind_velocity)
    v_ver, norm_v_ver, v_hor, norm_v_hor = _component_decomposition(vr)

    a_gravity = -g * _VER
    if use_men:
        C_D = drag_coefficient_men(alpha)
        C_L = lift_coefficient_men(alpha)
    else:
        C_D = drag_coefficient_women(alpha)
        C_L = lift_coefficient_women(alpha)

    drag = C_D * rho * area * np.sin(alphax) * norm_v_hor * v_hor * 0.5
    lift = C_L * rho * area * np.cos(alphax) * norm_v_ver * v_ver * 0.5
    a_com = a_gravity - (drag + lift) / m

    lever = -cp_offset * (np.cos(alphax) * _HOR + _VER * np.sin(alphax))
    angular_accel = np.dot(np.cross(lever, drag + lift), _Z) / I_perp * np.degrees(1.0)

    return a_com, angular_accel
