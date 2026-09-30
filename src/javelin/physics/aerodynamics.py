"""
Aerodynamic force and moment calculations for javelin flight.

Extracted and refactored from OldStructure/ProcessCSV/processCVSJ.py and
OldStructure/FlyModels/javelineRigid.py.

Coordinate convention:
    X = horizontal (throw direction), Y = vertical (up), Z = lateral (right)
    Body z = longitudinal axis (COM → front tip)

Data sources for coefficient functions:
    Best et al. (1995) — "Optimal Javelin Release" — base coefficient shapes.
    Polynomial fits to wind tunnel data for men's and women's javelins.
    The functions dragCm/sustCm (men) and dragCf/sustCf (women) are
    empirical polynomials in attack angle α [degrees].
"""

import numpy as np
from javelin.geometry.segments import mens_competition_javelin
from javelin.geometry.hollow_shell import JavelinHollowShell


# ---------------------------------------------------------------------------
# Default reference parameters (men's javelin from hollow shell model)
# ---------------------------------------------------------------------------
_DEFAULT_SHELL = JavelinHollowShell(mens_competition_javelin())
DEFAULT_MASS = _DEFAULT_SHELL.mass
DEFAULT_LENGTH = _DEFAULT_SHELL.length
DEFAULT_COM_FRONT = _DEFAULT_SHELL.com_from_tip
DEFAULT_I_PERP = _DEFAULT_SHELL.I_perp
DEFAULT_AREA = 0.04725      # reference cross-sectional area [m²]
DEFAULT_RHO = 1.18           # air density at 25 °C [kg/m³]


# ---------------------------------------------------------------------------
# Coefficient functions (legacy polynomial fits)
# ---------------------------------------------------------------------------

# --- Men's javelin ---

def drag_coefficient_men(alpha):
    """
    Drag coefficient C_D for a men's javelin.

    Parameters
    ----------
    alpha : float
        Attack angle [degrees].

    Returns
    -------
    C_D : float
    """
    a = float(alpha)
    return -2e-6 * a**3 + 0.000242 * a**2 + 0.0077


def lift_coefficient_men(alpha):
    """
    Lift coefficient C_L for a men's javelin.

    Parameters
    ----------
    alpha : float
        Attack angle [degrees].

    Returns
    -------
    C_L : float
    """
    a = float(alpha) + 5.0
    return -2e-6 * a**3 + 0.000235 * a**2 + 0.001 * a


# --- Women's javelin ---

def drag_coefficient_women(alpha):
    """
    Drag coefficient C_D for a women's javelin.

    Parameters
    ----------
    alpha : float
        Attack angle [degrees].

    Returns
    -------
    C_D : float
    """
    a = float(alpha)
    return -1.4e-6 * a**3 + 0.00018 * a**2 + 0.0075


def lift_coefficient_women(alpha):
    """
    Lift coefficient C_L for a women's javelin.

    Parameters
    ----------
    alpha : float
        Attack angle [degrees].

    Returns
    -------
    C_L : float
    """
    a = float(alpha) + 5.0
    return -1e-6 * a**3 + 0.00012 * a**2 + 0.0025 * a


# ---------------------------------------------------------------------------
# Moment coefficient
# ---------------------------------------------------------------------------

def moment_coefficient_men(alpha):
    """
    Pitching moment coefficient C_M about COM for a men's javelin.

    Computed from CP offset relative to COM. The legacy code assumes CP
    at the geometric centre (offset = L/2 - COM_from_front from COM),
    giving C_M = C_L * (CP_offset / L) * (L / reference_length).

    Parameters
    ----------
    alpha : float
        Attack angle [degrees].

    Returns
    -------
    C_M : float
        Pitching moment coefficient (positive = nose-up).
    """
    d = (DEFAULT_LENGTH / 2.0) - DEFAULT_COM_FRONT
    C_L = lift_coefficient_men(alpha)
    return C_L * d / DEFAULT_LENGTH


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
# Forces and moments
# ---------------------------------------------------------------------------

def aerodynamic_forces_and_moments(javelin, wind_velocity, air_density=None,
                                   use_men_coefficients=True):
    """
    Compute full 3D aerodynamic force and moment in body frame.

    Uses the empirical polynomial coefficient functions. The centre of
    pressure (CP) position is computed from the javelin geometry.

    Parameters
    ----------
    javelin : Javelin
    wind_velocity : array_like, shape (3,)
    air_density : float, optional
        Defaults to DEFAULT_RHO (1.18 kg/m³).
    use_men_coefficients : bool
        True for men's coefficients, False for women's.

    Returns
    -------
    force_body : ndarray (3,)
        Aerodynamic force in body frame [N].
    moment_body : ndarray (3,)
        Aerodynamic moment about COM in body frame [N·m].
    """
    if air_density is None:
        air_density = DEFAULT_RHO

    state = compute_aerodynamic_state(javelin, wind_velocity)
    speed = state["speed"]
    if speed < 1e-12:
        return np.zeros(3), np.zeros(3)

    alpha_deg = state["alpha_deg"]
    v_body_dir = state["v_air_body"] / speed
    q = 0.5 * air_density * speed**2 * DEFAULT_AREA

    if use_men_coefficients:
        C_D = drag_coefficient_men(alpha_deg)
        C_L = lift_coefficient_men(alpha_deg)
    else:
        C_D = drag_coefficient_women(alpha_deg)
        C_L = lift_coefficient_women(alpha_deg)

    # Drag: opposes the relative wind
    force_body = -C_D * q * v_body_dir

    # Lift: perpendicular to both v_air and body z-axis
    z_body = np.array([0., 0., 1.])
    lift_dir = np.cross(v_body_dir, z_body)
    lift_norm = np.linalg.norm(lift_dir)
    if lift_norm > 1e-12:
        lift_dir /= lift_norm
        force_body += C_L * q * lift_dir

    # Moment: CP offset from COM along body z produces pitching moment
    d = (javelin.length / 2.0) - javelin.com_from_front
    cp_offset_body = np.array([0., 0., d])
    moment_body = np.cross(cp_offset_body, force_body)

    return force_body, moment_body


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
