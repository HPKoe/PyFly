"""Lift, drag and moment of a body with a symmetry axis, in vector form.

The lift lies in the plane of the airflow ``v_hat`` and the body axis ``z_b``::

    z_perp = z_b - (z_b · v_hat) v_hat
    e_L    = z_perp / ||z_perp||          (if ||z_perp|| > eps)
    F_L    = C_L(alpha) q e_L

A nose above the airflow therefore gives upward lift, and there is no force
perpendicular to that plane.
"""

import numpy as np

from pyfly.core.transforms import orthonormal_basis_from_z

# Below this length of z_perp the lift direction is undefined (α = 0° or 180°).
LIFT_DIRECTION_EPS = 1e-10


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
        Unit vector along the body axis, COM → leading end (world frame).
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
    if z_perp_norm > LIFT_DIRECTION_EPS:
        e_lift = z_perp / z_perp_norm
        f_lift = float(cl) * float(q) * e_lift
    else:
        f_lift = np.zeros(3)

    return f_drag, f_lift


def aero_force_moment(v_hat, z_b, air_density, area,
                      cd_func, cl_func, cp_offset,
                      speed=1.0, body_matrix=None, valid_deg=(0.0, 90.0)):
    """
    Full aerodynamic force (world) and moment (body) for one state.

    Parameters
    ----------
    v_hat : array_like, shape (3,)
        Unit vector along the relative air velocity (world frame).
    z_b : array_like, shape (3,)
        Unit vector along the body axis COM → leading end (world frame).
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

    valid_deg : tuple, optional
        Supported range of the angle of attack; only sets ``out_of_validity``.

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
        "out_of_validity": not valid_deg[0] <= alpha_deg <= valid_deg[1],
        "lift_defined": bool(z_perp_norm > LIFT_DIRECTION_EPS),
    }
    return force_world, moment_body, info
