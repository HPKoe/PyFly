"""
Aerodynamic force and moment calculations for javelin flight.

Coordinate convention (see :mod:`pyfly.core.conventions`):
    X = FWD (horizontal throw direction)
    Y = UP  (vertical)
    Z = LAT (lateral right)
    Body z = longitudinal axis (COM → front tip)

The force and moment geometry is in :mod:`pyfly.core.aerodynamics`.

Data sources for coefficient functions:
    Best et al. (1995) — "Optimal Javelin Release" — base coefficient shapes.
    Polynomial fits to wind tunnel data for men's and women's javelins.
    The functions drag_coefficient_men/lift_coefficient_men (and the women
    variants) are empirical polynomials in attack angle α [degrees].
"""

import numpy as np

from pyfly.implements.javelin import params as _params
from pyfly.core.aerodynamics import aero_force_moment, compute_aero_force
from pyfly.core.equations import _quat_to_rotmat


# ---------------------------------------------------------------------------
# Default reference parameters (single source: params.py)
# ---------------------------------------------------------------------------
DEFAULT_MASS = _params.MASS
DEFAULT_LENGTH = _params.LENGTH
DEFAULT_COM_FRONT = _params.COM_FROM_TIP
DEFAULT_I_PERP = _params.I_PERP
REFERENCE_AREA = _params.REFERENCE_AREA
DEFAULT_AREA = REFERENCE_AREA      # backward-compatible alias
DEFAULT_RHO = _params.RHO_AIR


# ---------------------------------------------------------------------------
# Coefficient functions (defined in params.py, available here for convenience)
# ---------------------------------------------------------------------------
drag_coefficient_men = _params.drag_coefficient_men
lift_coefficient_men = _params.lift_coefficient_men
drag_coefficient_women = _params.drag_coefficient_women
lift_coefficient_women = _params.lift_coefficient_women
moment_coefficient_men = _params.moment_coefficient_men


def moment_coefficient_women(alpha):
    """
    Pitching moment coefficient C_M about COM for a women's javelin.
    """
    raise NotImplementedError("Women's moment coefficient not yet implemented")


# ---------------------------------------------------------------------------
# Aerodynamic state
# ---------------------------------------------------------------------------

def compute_aerodynamic_state(javelin, wind_velocity, air_density=DEFAULT_RHO):
    """
    Compute aerodynamic state quantities: relative wind, AoA, dynamic pressure.

    Parameters
    ----------
    javelin : Javelin
        Javelin body with position, velocity, orientation.
    wind_velocity : array_like, shape (3,)
        Wind velocity in world coordinates [m/s].
    air_density : float
        Air density [kg/m³].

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
        "q": 0.5 * air_density * speed**2,
    }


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

    state = compute_aerodynamic_state(javelin, wind_velocity, air_density)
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
# Aerodynamics callback factory
# ---------------------------------------------------------------------------

def make_aero_forces_func(javelin, air_density, reference_area,
                           use_men_coefficients=True,
                           drag_coeff_func=None, lift_coeff_func=None,
                           wind_velocity=None):
    """
    Aerodynamics callback for ``core.equations.compute_state_derivative``.
    """
    if drag_coeff_func is None:
        drag_coeff_func = drag_coefficient_men if use_men_coefficients else drag_coefficient_women
    if lift_coeff_func is None:
        lift_coeff_func = lift_coefficient_men if use_men_coefficients else lift_coefficient_women

    cp_offset = javelin.com_from_front - (javelin.length / 2.0)

    if wind_velocity is not None:
        wind = np.asarray(wind_velocity, dtype=float).reshape(3)
    else:
        wind = np.zeros(3)

    def aero_func(state):
        if np.any(np.isnan(state)) or np.any(np.isinf(state)):
            return np.zeros(3), np.zeros(3)

        v = state[3:6]
        q_raw = state[6:10]

        qn = np.linalg.norm(q_raw)
        if qn < 1e-12:
            return np.zeros(3), np.zeros(3)
        q = q_raw / qn
        R_mat = _quat_to_rotmat(q)
        z_b = R_mat[:, 2]
        z_b = z_b / np.linalg.norm(z_b)

        v_air_world = v - wind
        speed = np.linalg.norm(v_air_world)
        if speed < 1e-12:
            return np.zeros(3), np.zeros(3)
        v_hat = v_air_world / speed

        f_world, m_body, _ = aero_force_moment(
            v_hat, z_b,
            air_density=air_density,
            area=reference_area,
            cd_func=drag_coeff_func,
            cl_func=lift_coeff_func,
            cp_offset=cp_offset,
            speed=speed,
            body_matrix=R_mat,
        )
        f_body = R_mat.T @ f_world
        return f_body, m_body

    return aero_func


# ---------------------------------------------------------------------------
# Pitch damping (crossflow estimate)
# ---------------------------------------------------------------------------

CROSSFLOW_DRAG = 1.2        # drag coefficient of a cylinder across the flow


def make_pitch_damping(shell, crossflow_drag=CROSSFLOW_DRAG, n_stations=60):
    """Moment that opposes the pitching of the javelin [N m].

    Every slice of the shaft feels the drag of a cylinder across the local
    flow (Hubbard & Bergman 1989).  The rotation changes that local flow; the
    damping is the moment with rotation minus the moment without it, so the
    static moment of the aerodynamic model is not counted twice.  An
    estimate: no measured pitch-damping coefficient was found for the javelin.

    Returns ``f(v_air_body, omega_body, air_density) -> (Mx, My, 0)`` for
    :class:`pyfly.core.implement.AeroModel`.
    """
    tip = shell.com_from_tip
    edges = np.linspace(tip - shell.length, tip, n_stations + 1)
    z = 0.5 * (edges[1:] + edges[:-1])             # body z of each slice
    dz = np.diff(edges)
    distance_from_tip = tip - z
    diameter = np.zeros_like(z)
    for seg in shell.segments:
        inside = (distance_from_tip >= seg.position) & (
            distance_from_tip <= seg.position + seg.length)
        local = seg.r_start + (seg.r_end - seg.r_start) * (
            distance_from_tip[inside] - seg.position) / seg.length
        diameter[inside] = np.maximum(diameter[inside], 2.0 * local)
    weight = 0.5 * crossflow_drag * diameter * dz

    def moment(v_body, omega_body, rho):
        u, w_rot = np.asarray(v_body, dtype=float), np.asarray(omega_body, dtype=float)
        # velocity of each slice through the air, across the axis: v + omega x r
        cx = u[0] + w_rot[1] * z
        cy = u[1] - w_rot[0] * z
        speed = np.hypot(cx, cy)
        still = np.hypot(u[0], u[1])
        # the drag of a slice opposes its motion
        fx = -rho * weight * (speed * cx - still * u[0])
        fy = -rho * weight * (speed * cy - still * u[1])
        # M = r x F with r = (0, 0, z)
        return (float(-np.sum(z * fy)), float(np.sum(z * fx)), 0.0)

    return moment
