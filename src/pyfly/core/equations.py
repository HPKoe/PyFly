"""
Six-degree-of-freedom equations of motion for a rigid body with a symmetry axis.

State vector (13 components)::

    s = [x, y, z,          # COM position in world frame [m]
         vx, vy, vz,       # COM velocity in world frame [m/s]
         qx, qy, qz, qw,   # Orientation quaternion [x, y, z, w] (scalar LAST)
         wx, wy, wz]        # Angular velocity in body frame [rad/s]

Translational:  m * dv/dt = F_gravity + F_aero          (world frame)
Rotational:     I * domega/dt = M_aero - omega × (I * omega)    (body frame)
Quaternion:     dq/dt = 0.5 * q ⊗ (0, omega_body)      (body rates)

Coordinate system (see :mod:`pyfly.core.conventions`):
    X = FWD (horizontal throw direction)
    Y = UP  (vertical)
    Z = LAT (lateral right)

This is the readable vector form.  Flights are calculated with the faster
:func:`pyfly.core.flight.make_derivative`; the tests compare both.

Angular velocity ``ω`` is expressed and integrated in the **body** frame.
"""

import numpy as np
from scipy.spatial.transform import Rotation as R

from pyfly.core.conventions import QX, QY, QZ, QW, FWD, UP, LAT
from pyfly.core.environment import GRAVITY


# ---------------------------------------------------------------------------
# Fast quaternion helpers (avoids scipy.Rotation in the hot loop)
# ---------------------------------------------------------------------------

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
    """Return a normalised copy of a quaternion (unchanged when zero)."""
    n = np.sqrt(q[QX]**2 + q[QY]**2 + q[QZ]**2 + q[QW]**2)
    return q / n if n > 0 else np.array(q, dtype=float)


# ---------------------------------------------------------------------------
# 6-DOF equations of motion
# ---------------------------------------------------------------------------

def compute_state_derivative(t, state, mass, I_perp, I_parallel,
                              gravity=GRAVITY,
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
    aero_forces_func : callable, optional
        ``f(state) -> (F_aero_body, M_aero_body)``.  Wind belongs in here.

    Returns
    -------
    dstate_dt : ndarray (13,)
    """
    if np.any(np.isnan(state)) or np.any(np.isinf(state)):
        return np.zeros(13)

    vx, vy, vz = state[3], state[4], state[5]
    q_unit = _normalise_q(state[6:10])   # the caller's state stays unchanged
    wx, wy, wz = state[10], state[11], state[12]

    # --- Translational dynamics (world frame) ---
    F_total_world = np.array([0.0, -mass * gravity, 0.0])

    if aero_forces_func is not None:
        F_aero_body, M_aero_body = aero_forces_func(state)
        R_mat = _quat_to_rotmat(q_unit)
        F_aero_world = R_mat @ F_aero_body
        F_total_world += F_aero_world
    else:
        M_aero_body = np.zeros(3)

    dvx_dt = F_total_world[FWD] / mass
    dvy_dt = F_total_world[UP] / mass
    dvz_dt = F_total_world[LAT] / mass

    # --- Rotational dynamics (body frame) ---
    # Euler's equations for the diagonal inertia (I_perp, I_perp, I_parallel).
    d_inertia = I_perp - I_parallel
    domega_dt = np.array([
        (M_aero_body[0] + d_inertia * wy * wz) / I_perp,
        (M_aero_body[1] - d_inertia * wx * wz) / I_perp,
        M_aero_body[2] / I_parallel,
    ])

    # --- Quaternion kinematics ---
    omega_quat = np.array([wx, wy, wz, 0.0])
    dq_dt = 0.5 * _quat_multiply(q_unit, omega_quat)

    dstate = np.zeros(13)
    dstate[0:3] = np.array([vx, vy, vz])
    dstate[3:6] = np.array([dvx_dt, dvy_dt, dvz_dt])
    dstate[6:10] = dq_dt
    dstate[10:13] = domega_dt
    return dstate


# ---------------------------------------------------------------------------
# State packing / unpacking
# ---------------------------------------------------------------------------

def extract_state(body):
    """Pack a RigidBody into the 13-element state vector."""
    state = np.zeros(13)
    state[0:3] = body.position
    state[3:6] = body.velocity
    state[6:10] = body.orientation_quat
    state[10:13] = body.angular_velocity_body
    return state


def update_body_from_state(body, state):
    """Update a RigidBody from the 13-element state vector."""
    body.position[:] = state[0:3]
    body.velocity[:] = state[3:6]
    body.rotation = R.from_quat(state[6:10])
    body.angular_velocity_body[:] = state[10:13]