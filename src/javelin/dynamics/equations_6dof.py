"""
Six-degree-of-freedom equations of motion for a rigid javelin.

State vector (13 components)::

    s = [x, y, z,          # COM position in world frame [m]
         vx, vy, vz,       # COM velocity in world frame [m/s]
         qx, qy, qz, qw,   # Orientation quaternion [x, y, z, w] (scalar LAST)
         wx, wy, wz]        # Angular velocity in body frame [rad/s]

Translational:  m * dv/dt = F_gravity + F_aero          (world frame)
Rotational:     I * domega/dt = M_aero - omega × (I * omega)    (body frame)
Quaternion:     dq/dt = 0.5 * q ⊗ (0, omega_body)      (body rates)

Coordinate system (see :mod:`javelin.physics.conventions`):
    X = FWD (horizontal throw direction)
    Y = UP  (vertical)
    Z = LAT (lateral right)

Angular velocity ``ω`` is expressed and integrated in the **body** frame.
"""

import numpy as np
from scipy.spatial.transform import Rotation as R

from javelin.physics.conventions import QX, QY, QZ, QW, FWD, UP, LAT


# ---------------------------------------------------------------------------
# Fast quaternion helpers (avoids scipy.Rotation in the hot loop)
# ---------------------------------------------------------------------------

def _quat_to_body_z(q):
    """Extract body z-axis from quaternion [x,y,z,w] without scipy."""
    x, y, z, w = q[0], q[1], q[2], q[3]
    z_x = 2*(x*z + y*w)
    z_y = 2*(y*z - x*w)
    z_z = 1 - 2*(x*x + y*y)
    return np.array([z_x, z_y, z_z])


def _quat_to_rotmat(q):
    """Rotation matrix body→world from quaternion [x,y,z,w] without scipy."""
    x, y, z, w = q[0], q[1], q[2], q[3]
    xx, yy, zz = 2*x*x, 2*y*y, 2*z*z
    xy, xz, xw = 2*x*y, 2*x*z, 2*x*w
    yz, yw, zw = 2*y*z, 2*y*w, 2*z*w
    return np.array([
        [1 - yy - zz, xy - zw, xz + yw],
        [xy + zw, 1 - xx - zz, yz - xw],
        [xz - yw, yz + xw, 1 - xx - yy],
    ])


# ---------------------------------------------------------------------------
# Quaternion algebra (scalar-last [x,y,z,w])
# ---------------------------------------------------------------------------

def _quat_multiply(p, q):
    """
    Hamilton quaternion product p * q in ``[x, y, z, w]`` format.

    ``i*j*k = -1`` (Hamilton, right-handed).
    """
    px, py, pz, pw = p
    qx, qy, qz, qw = q
    return np.array([
        pw * qx + px * qw + py * qz - pz * qy,   # x
        pw * qy - px * qz + py * qw + pz * qx,   # y
        pw * qz + px * qy - py * qx + pz * qw,   # z
        pw * qw - px * qx - py * qy - pz * qz,   # w
    ])


def _quat_conjugate(q):
    """Conjugate of a quaternion in [x,y,z,w] format (inverse for unit)."""
    return np.array([-q[QX], -q[QY], -q[QZ], q[QW]])


def _normalise_q(q):
    """Normalise a quaternion in-place and return it."""
    n = np.sqrt(q[QX]**2 + q[QY]**2 + q[QZ]**2 + q[QW]**2)
    if n > 0:
        q[:] /= n
    return q


# ---------------------------------------------------------------------------
# 6-DOF equations of motion
# ---------------------------------------------------------------------------

def compute_state_derivative(t, state, mass, I_perp, I_parallel,
                              gravity=9.81267, wind_velocity=None,
                              aero_forces_func=None):
    """
    Right-hand side of the 6-DOF equations of motion.

    Parameters
    ----------
    t : float
    state : ndarray (13,)
        ``[x,y,z, vx,vy,vz, qx,qy,qz,qw, wx,wy,wz]``.
    mass : float
    I_perp : float
    I_parallel : float
    gravity : float
    wind_velocity : ndarray (3,), optional
    aero_forces_func : callable, optional
        ``f(state) -> (F_aero_body, M_aero_body)``.

    Returns
    -------
    dstate_dt : ndarray (13,)
    """
    if np.any(np.isnan(state)) or np.any(np.isinf(state)):
        return np.zeros(13)

    vx, vy, vz = state[3], state[4], state[5]
    qx, qy, qz, qw = state[6], state[7], state[8], state[9]
    wx, wy, wz = state[10], state[11], state[12]

    # --- Translational dynamics (world frame) ---
    F_total_world = np.array([0.0, -mass * gravity, 0.0])

    if aero_forces_func is not None:
        F_aero_body, M_aero_body = aero_forces_func(state)
        R_mat = _quat_to_rotmat(np.array([qx, qy, qz, qw]))
        F_aero_world = R_mat @ F_aero_body
        F_total_world += F_aero_world
    else:
        M_aero_body = np.zeros(3)

    dvx_dt = F_total_world[FWD] / mass
    dvy_dt = F_total_world[UP] / mass
    dvz_dt = F_total_world[LAT] / mass

    # --- Rotational dynamics (body frame) ---
    I_body = np.diag([I_perp, I_perp, I_parallel])
    omega = np.array([wx, wy, wz])
    omega_cross_I_omega = np.cross(omega, I_body @ omega)
    domega_dt = np.linalg.solve(I_body, M_aero_body - omega_cross_I_omega)

    # --- Quaternion kinematics ---
    _normalise_q(state[6:10])
    qx, qy, qz, qw = state[6], state[7], state[8], state[9]

    omega_quat = np.array([wx, wy, wz, 0.0])
    dq_dt = 0.5 * _quat_multiply(np.array([qx, qy, qz, qw]), omega_quat)

    dstate = np.zeros(13)
    dstate[0:3] = np.array([vx, vy, vz])
    dstate[3:6] = np.array([dvx_dt, dvy_dt, dvz_dt])
    dstate[6:10] = dq_dt
    dstate[10:13] = domega_dt
    return dstate


# ---------------------------------------------------------------------------
# Aerodynamics callback factory
# ---------------------------------------------------------------------------

def make_aero_forces_func(javelin, air_density, reference_area,
                           use_men_coefficients=True,
                           drag_coeff_func=None, lift_coeff_func=None,
                           wind_velocity=None):
    """
    Build a fast aerodynamics callback for ``compute_state_derivative``.

    Uses a precomputed CP offset and avoids scipy Rotation inside the hot
    loop by computing the body→world rotation matrix from the quaternion
    components directly.
    """
    from javelin.physics.params import (
        drag_coefficient_men, lift_coefficient_men,
        drag_coefficient_women, lift_coefficient_women,
    )
    from javelin.physics.aerodynamics import aero_force_moment as _aero_fm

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

        f_world, m_body, _ = _aero_fm(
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
# State packing / unpacking
# ---------------------------------------------------------------------------

def extract_state_from_javelin(javelin):
    """Pack a Javelin object into the 13-element state vector."""
    state = np.zeros(13)
    state[0:3] = javelin.position
    state[3:6] = javelin.velocity
    state[6:10] = javelin.orientation_quat
    state[10:13] = javelin.angular_velocity_body
    return state


def update_javelin_from_state(javelin, state):
    """Update a Javelin object's state from the 13-element state vector."""
    javelin.position[:] = state[0:3]
    javelin.velocity[:] = state[3:6]
    javelin.rotation = R.from_quat(state[6:10])
    javelin.angular_velocity_body[:] = state[10:13]