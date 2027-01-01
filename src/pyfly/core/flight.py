"""Flight of any implement from release to landing.

``fly`` integrates the six-degree-of-freedom equations of a rigid body with a
symmetry axis.  The state vector is the same for all implements::

    [x, y, z,  vx, vy, vz,  qx, qy, qz, qw,  wx, wy, wz]

position and velocity of the centre of mass in world coordinates, attitude
quaternion (scalar last) and angular velocity in body coordinates.
"""

from math import atan2, degrees, hypot, sqrt

import numpy as np
from scipy.spatial.transform import Rotation

from pyfly.core.environment import Environment
from pyfly.core.integrator import simulate_flight
from pyfly.core.transforms import orthonormal_basis_from_z

MAX_TURN_PER_STEP = 0.25     # [rad] RK4 needs a small turn per step
_NO_DIRECTION = 1e-10        # below this sine the lift direction is undefined


def make_derivative(implement, env):
    """Right-hand side ``f(t, state) -> ndarray(13)`` for one implement.

    Written with plain floats, because this function takes nearly all of the
    computing time.  ``core.equations`` holds the same equations in vector
    form; a test compares both.
    """
    aero = implement.aero
    cd_func, cl_func, cm_func = aero.drag, aero.lift, aero.moment
    cp, damping, disc = aero.cp_offset, aero.damping, aero.angle == "plane"
    half_rho_area = 0.5 * env.air_density * aero.area
    length, mass, rho = aero.length, implement.mass, env.air_density
    I_t, I_a = implement.inertia_transverse, implement.inertia_axial
    dI, g = I_t - I_a, env.gravity
    wind_x, wind_y, wind_z = env.wind

    def derivative(t, state):
        _, _, _, vx, vy, vz, qx, qy, qz, qw, wx, wy, wz = state.tolist()
        n = sqrt(qx*qx + qy*qy + qz*qz + qw*qw)
        if n > 0:
            qx, qy, qz, qw = qx/n, qy/n, qz/n, qw/n
        ax, ay, az = 0.0, -g, 0.0
        mx = my = mz = 0.0

        ux, uy, uz = vx - wind_x, vy - wind_y, vz - wind_z
        speed = sqrt(ux*ux + uy*uy + uz*uz)
        if speed > 1e-12 and half_rho_area > 0.0:
            ux, uy, uz = ux/speed, uy/speed, uz/speed
            # Body axes in world coordinates (columns of the rotation matrix)
            x1, x2, x3 = 1 - 2*(qy*qy + qz*qz), 2*(qx*qy + qz*qw), 2*(qx*qz - qy*qw)
            y1, y2, y3 = 2*(qx*qy - qz*qw), 1 - 2*(qx*qx + qz*qz), 2*(qy*qz + qx*qw)
            z1, z2, z3 = 2*(qx*qz + qy*qw), 2*(qy*qz - qx*qw), 1 - 2*(qx*qx + qy*qy)

            c = z1*ux + z2*uy + z3*uz
            px, py, pz = z1 - c*ux, z2 - c*uy, z3 - c*uz    # axis across the flow
            s = sqrt(px*px + py*py + pz*pz)
            alpha = degrees(atan2(s, c))
            sign = 1.0
            if disc:
                alpha -= 90.0
                if alpha < 0.0:
                    alpha, sign = -alpha, -1.0

            Q = half_rho_area * speed * speed
            drag = Q * cd_func(alpha)
            fx, fy, fz = -drag*ux, -drag*uy, -drag*uz
            if s > _NO_DIRECTION:
                lift = sign * Q * cl_func(alpha) / s
                fx, fy, fz = fx + lift*px, fy + lift*py, fz + lift*pz
                if cm_func is not None:
                    m = sign * Q * length * cm_func(alpha) / s
                    # u x z: turns the leading end up, away from the airflow
                    tx, ty, tz = uy*z3 - uz*z2, uz*z1 - ux*z3, ux*z2 - uy*z1
                    mx = m * (tx*x1 + ty*x2 + tz*x3)
                    my = m * (tx*y1 + ty*y2 + tz*y3)
            if cp is not None:
                mx -= cp * (fx*y1 + fy*y2 + fz*y3)
                my += cp * (fx*x1 + fy*x2 + fz*x3)
            if damping is not None:
                v_body = (speed*(ux*x1 + uy*x2 + uz*x3),
                          speed*(ux*y1 + uy*y2 + uz*y3), speed*c)
                dx, dy, dz = damping(v_body, (wx, wy, wz), rho)
                mx, my, mz = mx + dx, my + dy, mz + dz
            ax, ay, az = fx/mass, fy/mass - g, fz/mass

        return np.array((
            vx, vy, vz, ax, ay, az,
            0.5*(qw*wx + qy*wz - qz*wy),
            0.5*(qw*wy - qx*wz + qz*wx),
            0.5*(qw*wz + qx*wy - qy*wx),
            0.5*(-qx*wx - qy*wy - qz*wz),
            (mx + dI*wy*wz) / I_t,
            (my - dI*wx*wz) / I_t,
            mz / I_a,
        ))

    return derivative


def body_axis(state):
    """Symmetry axis (body z) in world coordinates for one or more states."""
    q = np.asarray(state)[..., 6:10]
    q = q / np.linalg.norm(q, axis=-1, keepdims=True)
    x, y, z, w = np.moveaxis(q, -1, 0)
    return np.stack([2*(x*z + y*w), 2*(y*z - x*w), 1 - 2*(x*x + y*y)], axis=-1)


def alpha_history(states, wind=(0.0, 0.0, 0.0), kind="axis"):
    """Angle of attack against the air for every state [deg]; 0 without airflow."""
    states = np.atleast_2d(states)
    v = states[:, 3:6] - np.asarray(wind, dtype=float)
    z = body_axis(states)
    along = np.einsum("ij,ij->i", v, z)
    across = np.linalg.norm(np.cross(v, z), axis=1)
    alpha = np.degrees(np.arctan2(across, along))
    if kind == "plane":
        alpha = alpha - 90.0
    return np.where(np.linalg.norm(v, axis=1) > 1e-12, alpha, 0.0)


def axis_to_quaternion(axis):
    """Attitude ``[x, y, z, w]`` whose body z points along ``axis``.

    The roll about the axis follows :func:`~pyfly.core.transforms.orthonormal_basis_from_z`.
    """
    return Rotation.from_matrix(orthonormal_basis_from_z(axis)).as_quat()


def make_state(position, velocity, axis, omega_world=(0.0, 0.0, 0.0), spin=0.0):
    """State vector from the release conditions.

    Parameters
    ----------
    axis : array_like (3,) — direction of the symmetry axis, world coordinates.
    omega_world : array_like (3,) — rotation across the axis [rad/s], world
        coordinates.  Only the part across the axis is used.
    spin : float — rotation about the axis [rad/s], right-hand rule.
    """
    q = axis_to_quaternion(axis)
    state = np.concatenate([position, velocity, q, np.zeros(3)]).astype(float)
    axis = body_axis(state)
    omega = np.asarray(omega_world, dtype=float)
    omega = omega - np.dot(omega, axis) * axis + spin * axis
    state[10:13] = _world_to_body(q, omega)
    return state


def _world_to_body(q, v):
    """Rotate a world vector into the body frame."""
    u, w = -np.asarray(q[:3]), q[3]
    return v + 2.0 * np.cross(u, np.cross(u, v) + w * np.asarray(v))


def fly(implement, state, env=None, dt=0.002, t_max=15.0, method="rk4",
        detect_landing=True):
    """
    Simulate one flight until the implement lands.

    Parameters
    ----------
    implement : Implement
    state : ndarray (13,) — release state, see :func:`make_state`.
    env : Environment, optional
    dt : float — time step [s].  It has to resolve the spin; use
        :func:`time_step_for_spin`.
    t_max : float — the flight fails if it has not landed by then [s].
    method : str — ``"rk4"`` (fixed step) or a ``scipy.integrate.solve_ivp``
        method with adaptive step and ``dt`` as the largest step.
    detect_landing : bool — False flies through the ground until ``t_max``.

    Returns
    -------
    dict with keys

        success : bool — the implement reached the ground.
        failure : str or None — reason if it did not.
        t, y : ndarrays — times and states up to the first step below ground.
        impact_time, impact_state : interpolated to the first contact.
        distance : measured distance [m] by the rule of the implement.
        alpha_max_deg : largest angle of attack in the flight (absolute).
        valid : bool, reasons : list of str — physical and rule checks.
    """
    env = env or Environment()
    state = np.asarray(state, dtype=float)
    lowest = implement.lowest_point

    def clearance(s):
        qx, qy, qz, qw = s[6:10].tolist()
        n = qx*qx + qy*qy + qz*qz + qw*qw
        return float(s[1]) + lowest(2.0 * (qy*qz - qx*qw) / n)

    if detect_landing and clearance(state) <= 0:
        raw = {"success": False, "t": np.zeros(1), "y": state[None, :],
               "impact_time": None, "impact_state": None,
               "failure_reason": "released at or below the ground"}
    else:
        raw = simulate_flight(make_derivative(implement, env), state, dt=dt,
                              t_max=t_max, method=method,
                              clearance=clearance if detect_landing else _never)
    y, impact = raw["y"], raw["impact_state"]
    out = {
        "success": raw["success"], "failure": raw.get("failure_reason"),
        "t": raw["t"], "y": y,
        "impact_time": raw["impact_time"], "impact_state": impact,
        "distance": None,
        "alpha_max_deg": float(np.abs(alpha_history(
            y, env.wind, implement.aero.angle)).max()),
    }
    if raw["success"]:
        out["distance"] = float(
            implement.measure(impact) if implement.measure
            else hypot(impact[0] - y[0, 0], impact[2] - y[0, 2]))
    out["reasons"] = _broken_rules(implement, out)
    out["valid"] = not out["reasons"]
    return out


def _never(state):
    """Clearance of a flight that ignores the ground."""
    return 1.0


def _broken_rules(implement, flight):
    """Why a flight cannot be used as a result (empty list: valid)."""
    if not flight["success"]:
        return [flight["failure"]]
    reasons = []
    low, high = implement.aero.valid_deg
    limit = max(abs(low), abs(high))
    if flight["alpha_max_deg"] > limit:
        reasons.append(f"alpha_max={flight['alpha_max_deg']:.2f}° exceeds {limit:g}°")
    if implement.check_landing is not None:
        reasons += implement.check_landing(flight["impact_state"])
    return reasons


def time_step_for_spin(spin, dt=0.02):
    """Largest step up to ``dt`` [s] that still resolves the spin [rad/s]."""
    return min(dt, MAX_TURN_PER_STEP / max(abs(spin), 1e-12))
