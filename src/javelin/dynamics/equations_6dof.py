"""
Six-degree-of-freedom equations of motion for a rigid javelin.

State vector (13 components):
    s = [x, y, z,          # COM position in world frame [m]
         vx, vy, vz,       # COM velocity in world frame [m/s]
         qw, qx, qy, qz,   # Orientation quaternion [w, x, y, z] (unit)
         wx, wy, wz]        # Angular velocity in body frame [rad/s]

Translational:  m * dv/dt = F_gravity + F_aero          (world frame)
Rotational:     I * dω/dt = M_aero - ω × (I * ω)        (body frame)
Quaternion:     dq/dt = 0.5 * q ⊗ ω_quat                (body rates)

Coordinate system (right-hand rule):
    X = horizontal throw direction, Y = vertical up, Z = lateral right

Notation follows standard flight dynamics:
    V   = airspeed
    α   = angle of attack
    β   = sideslip angle
    p,q,r = body roll, pitch, yaw rates (ωx, ωy, ωz)
"""

import numpy as np
from scipy.spatial.transform import Rotation as R


def _quat_multiply(q, r):
    """
    Hamilton quaternion multiplication q * r (fully vectorised).

    Parameters
    ----------
    q, r : ndarray (4,)
        Quaternions [w, x, y, z].

    Returns
    -------
    ndarray (4,)
    """
    w1, x1, y1, z1 = q
    w2, x2, y2, z2 = r
    return np.array([
        w1*w2 - x1*x2 - y1*y2 - z1*z2,
        w1*x2 + x1*w2 + y1*z2 - z1*y2,
        w1*y2 - x1*z2 + y1*w2 + z1*x2,
        w1*z2 + x1*y2 - y1*x2 + z1*w2,
    ])


def _quat_conjugate(q):
    """Quaternion conjugate (inverse for unit quaternion)."""
    return np.array([q[0], -q[1], -q[2], -q[3]])


def compute_state_derivative(t, state, mass, I_perp, I_parallel,
                              gravity=9.81267, wind_velocity=None,
                              aero_forces_func=None):
    """
    Right-hand side of the 6-DOF equations of motion.

    Parameters
    ----------
    t : float
        Current time [s] (unused if aerodynamics is time-independent).
    state : ndarray (13,)
        State vector [x,y,z, vx,vy,vz, qw,qx,qy,qz, wx,wy,wz].
    mass : float
        Javelin mass [kg].
    I_perp : float
        Transverse moment of inertia [kg·m²].
    I_parallel : float
        Longitudinal moment of inertia [kg·m²].
    gravity : float
        Gravitational acceleration [m/s²].
    wind_velocity : ndarray (3,), optional
        Wind in world frame [m/s].
    aero_forces_func : callable, optional
        Function f(state) → (F_aero_body, M_aero_body).
        If None, only gravity acts.

    Returns
    -------
    dstate_dt : ndarray (13,)
        Time derivative of the state vector.
    """
    # NaN protection
    if np.any(np.isnan(state)) or np.any(np.isinf(state)):
        return np.zeros(13)

    x, y, z = state[0], state[1], state[2]
    vx, vy, vz = state[3], state[4], state[5]
    qw, qx, qy, qz = state[6], state[7], state[8], state[9]
    wx, wy, wz = state[10], state[11], state[12]

    # --- Translational dynamics (world frame) ---
    # Gravity: always acts in -Y direction
    F_total_world = np.array([0.0, -mass * gravity, 0.0])

    # Aerodynamic force (if provided)
    if aero_forces_func is not None:
        F_aero_body, M_aero_body = aero_forces_func(state)
        # Transform aero force from body to world
        R_mat = R.from_quat([qw, qx, qy, qz]).as_matrix()
        F_aero_world = R_mat @ F_aero_body
        F_total_world += F_aero_world
    else:
        M_aero_body = np.zeros(3)

    # dv/dt = F / m  (world frame)
    dvx_dt = F_total_world[0] / mass
    dvy_dt = F_total_world[1] / mass
    dvz_dt = F_total_world[2] / mass

    # --- Rotational dynamics (body frame) ---
    # Euler's equations: I * dω/dt + ω × (I * ω) = M
    # dω/dt = I^{-1} * (M - ω × (I * ω))
    I_body = np.diag([I_perp, I_perp, I_parallel])
    omega = np.array([wx, wy, wz])
    omega_cross_I_omega = np.cross(omega, I_body @ omega)
    # For axisymmetric body: ω × (I*ω) = [wx*wz*(I_par-I_perp),
    #                                     wy*wz*(I_par-I_perp), 0]
    domega_dt = np.linalg.solve(I_body, M_aero_body - omega_cross_I_omega)

    # --- Quaternion kinematics ---
    # Normalise quaternion to prevent drift
    q_norm = np.sqrt(qw*qw + qx*qx + qy*qy + qz*qz)
    if q_norm > 0:
        qw, qx, qy, qz = qw/q_norm, qx/q_norm, qy/q_norm, qz/q_norm

    # dq/dt = 0.5 * q ⊗ [0, ωx, ωy, ωz]
    omega_quat = np.array([0.0, wx, wy, wz])
    dq_dt = 0.5 * _quat_multiply(np.array([qw, qx, qy, qz]), omega_quat)

    # Assemble derivative vector
    dstate = np.zeros(13)
    dstate[0:3] = np.array([vx, vy, vz])           # dx/dt = v
    dstate[3:6] = np.array([dvx_dt, dvy_dt, dvz_dt])
    dstate[6:10] = dq_dt
    dstate[10:13] = domega_dt

    return dstate


def make_aero_forces_func(javelin, air_density, reference_area,
                           use_men_coefficients=True,
                           drag_coeff_func=None, lift_coeff_func=None,
                           wind_velocity=None):
    """
    Build an aerodynamics callback for use with compute_state_derivative.

    Parameters
    ----------
    javelin : Javelin
        Used for geometry (length, com_from_front) only.
    air_density : float
    reference_area : float
    use_men_coefficients : bool
    drag_coeff_func, lift_coeff_func : callable or None
        Override default coefficient functions. Signature: f(alpha_deg) → float.
    wind_velocity : array_like, shape (3,), optional
        Wind velocity in world coordinates [m/s].
        If None, assumed zero.

    Returns
    -------
    callable
        Function f(state) → (F_aero_body, M_aero_body).
    """
    from javelin.physics.params import (
        drag_coefficient_men, lift_coefficient_men,
        drag_coefficient_women, lift_coefficient_women,
    )

    if drag_coeff_func is None:
        drag_coeff_func = drag_coefficient_men if use_men_coefficients else drag_coefficient_women
    if lift_coeff_func is None:
        lift_coeff_func = lift_coefficient_men if use_men_coefficients else lift_coefficient_women

    length = javelin.length
    com_from_front = javelin.com_from_front
    # CP aft of COM → negative in body frame
    cp_offset = com_from_front - (length / 2.0)

    if wind_velocity is not None:
        wind = np.asarray(wind_velocity, dtype=float).reshape(3)
    else:
        wind = np.zeros(3)

    def aero_func(state):
        # NaN/inf protection
        if np.any(np.isnan(state)) or np.any(np.isinf(state)):
            return np.zeros(3), np.zeros(3)

        v = state[3:6]
        q_raw = state[6:10]
        wx, wy, wz = state[10], state[11], state[12]

        q_norm = np.linalg.norm(q_raw)
        if q_norm < 1e-12:
            return np.zeros(3), np.zeros(3)
        q = q_raw / q_norm
        R_mat = R.from_quat(q).as_matrix()
        orientation = R_mat[:, 2]  # body z in world

        # Relative wind in world frame (includes wind)
        v_air_world = v - wind
        speed = np.linalg.norm(v_air_world)
        if speed < 1e-12:
            return np.zeros(3), np.zeros(3)

        v_air_body = R_mat.T @ v_air_world
        v_body_dir = v_air_body / speed

        # AoA: angle between body z and relative wind
        cos_alpha = np.clip(np.dot(orientation, v_air_world / speed), -1.0, 1.0)
        alpha_deg = np.degrees(np.arccos(cos_alpha))

        q_dyn = 0.5 * air_density * speed**2 * reference_area

        C_D = drag_coeff_func(alpha_deg)
        C_L = lift_coeff_func(alpha_deg)

        # Drag: opposes relative wind
        F_body = -C_D * q_dyn * v_body_dir

        # Lift: perpendicular to v_air and body z
        z_body = np.array([0., 0., 1.])
        lift_dir = np.cross(v_body_dir, z_body)
        lift_norm = np.linalg.norm(lift_dir)
        if lift_norm > 1e-12:
            lift_dir /= lift_norm
            F_body += C_L * q_dyn * lift_dir

        # Pitching moment from CP offset
        cp_offset_body = np.array([0., 0., cp_offset])
        M_body = np.cross(cp_offset_body, F_body)

        return F_body, M_body

    return aero_func


def extract_state_from_javelin(javelin):
    """
    Pack a Javelin object into the 13-element state vector.

    Parameters
    ----------
    javelin : Javelin

    Returns
    -------
    state : ndarray (13,)
    """
    state = np.zeros(13)
    state[0:3] = javelin.position
    state[3:6] = javelin.velocity
    state[6:10] = javelin.orientation_quat
    state[10:13] = javelin.angular_velocity_body
    return state


def update_javelin_from_state(javelin, state):
    """
    Update a Javelin object's state from the 13-element state vector.

    Parameters
    ----------
    javelin : Javelin
    state : ndarray (13,)
    """
    javelin.position[:] = state[0:3]
    javelin.velocity[:] = state[3:6]
    javelin.rotation = R.from_quat(state[6:10])
    javelin.angular_velocity_body[:] = state[10:13]
