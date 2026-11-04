"""
Range optimization for javelin throws.

Finds optimal release parameters (theta, alpha) to maximize
range given a fixed release speed and optional wind.

Strategy: fine grid search over theta + alpha, then local refinement
with scipy.optimize.minimize (L-BFGS-B).
"""

import numpy as np
from scipy.optimize import minimize

from javelin.physics.javelin_class import Javelin
from javelin.physics.params import RHO_AIR, REFERENCE_AREA, RELEASE_HEIGHT
from javelin.physics.aerodynamics import DEFAULT_RHO, DEFAULT_AREA
from javelin.dynamics.equations_6dof import (
    compute_state_derivative,
    make_aero_forces_func,
    extract_state_from_javelin,
)
from javelin.dynamics.integrator import simulate_flight
from javelin.geometry.segments import mens_competition_javelin
from javelin.geometry.hollow_shell import JavelinHollowShell

_DEFAULT_SHELL = JavelinHollowShell(mens_competition_javelin())
_RELEASE_HEIGHT = 2.0  # per params.py (T4 specification)


def _compute_range_single(v0, theta_deg, alpha_deg, omega_axial, omega_pitch,
                           shell, gravity, wind_velocity=None):
    """Run 6-DOF flight and return range [m]. Returns -1 on failure."""
    try:
        if v0 <= 0 or theta_deg <= 0 or theta_deg >= 90:
            return -1.0

        theta = np.radians(theta_deg)
        alpha = np.radians(alpha_deg)

        vx = v0 * np.cos(theta)
        vy = v0 * np.sin(theta)

        # Attitude: javelin axis direction = theta + alpha in the vertical plane
        axis_x = np.cos(theta + alpha)
        axis_y = np.sin(theta + alpha)
        orientation = np.array([axis_x, axis_y, 0.0])

        # Angular velocity: axial spin (z-body) + pitch rate (y-body)
        ang_vel_body = np.array([0.0, omega_pitch, omega_axial])

        javelin = Javelin.from_hollow_shell(
            shell=shell,
            position=[0, _RELEASE_HEIGHT, 0],
            velocity=[vx, vy, 0],
            orientation=orientation,
            angular_velocity_body=ang_vel_body,
        )

        aero_func = make_aero_forces_func(
            javelin, DEFAULT_RHO, DEFAULT_AREA, use_men_coefficients=True,
            wind_velocity=wind_velocity,
        )

        def rhs(t, y):
            return compute_state_derivative(
                t, y, javelin.mass, javelin.I_perp, javelin.I_parallel,
                gravity=gravity, aero_forces_func=aero_func,
            )

        state0 = extract_state_from_javelin(javelin)
        result = simulate_flight(rhs, state0, dt=0.02, t_max=10.0)
        r = result["range"]
        return r if r is not None and r > 0 else -1.0
    except Exception:
        return -1.0


def maximize_range(v0, shell=None, gravity=9.81267,
                   theta_bounds=(15, 50), alpha_bounds=(-5, 25),
                   omega_axial=0.0, omega_pitch=0.0,
                   wind_velocity=None,
                   grid_theta_step=1.0, grid_alpha_step=1.0):
    """
    Find optimal release parameters to maximize range.

    Performs a grid search over theta and alpha, then local refinement
    with L-BFGS-B from the grid best point. Supports arbitrary wind
    and initial angular velocity.

    Parameters
    ----------
    v0 : float — release speed [m/s].
    shell : JavelinHollowShell, optional
    gravity : float
    theta_bounds : tuple (min, max) — release angle range [degrees].
    alpha_bounds : tuple (min, max) — angle of attack range [degrees].
    omega_axial : float — initial axial spin [rad/s] (body z).
    omega_pitch : float — initial pitch rate [rad/s] (body y).
    wind_velocity : array_like (3,), optional — wind in world [m/s].
    grid_theta_step : float — grid step for theta [degrees].
    grid_alpha_step : float — grid step for alpha [degrees].

    Returns
    -------
    dict with keys: theta_opt, alpha_opt, range_opt, success,
                    grid_range (max from grid), n_evaluations.
    """
    if shell is None:
        shell = _DEFAULT_SHELL

    # --- Grid search ---
    theta_grid = np.arange(theta_bounds[0], theta_bounds[1] + grid_theta_step,
                           grid_theta_step)
    alpha_grid = np.arange(alpha_bounds[0], alpha_bounds[1] + grid_alpha_step,
                           grid_alpha_step)

    best_range = -1.0
    best_theta = theta_bounds[0]
    best_alpha = alpha_bounds[0]
    n_eval = 0

    for theta in theta_grid:
        for alpha in alpha_grid:
            r = _compute_range_single(
                v0, theta, alpha, omega_axial, omega_pitch,
                shell, gravity, wind_velocity=wind_velocity,
            )
            n_eval += 1
            if r > best_range:
                best_range = r
                best_theta = theta
                best_alpha = alpha

    # --- Local refinement with L-BFGS-B ---
    def _neg_range(x):
        r = _compute_range_single(
            v0, x[0], x[1], omega_axial, omega_pitch,
            shell, gravity, wind_velocity=wind_velocity,
        )
        return -r if r > 0 else 1e9

    result = minimize(
        _neg_range,
        x0=[best_theta, best_alpha],
        method='L-BFGS-B',
        bounds=[theta_bounds, alpha_bounds],
        options={'ftol': 1e-12, 'gtol': 1e-8, 'maxiter': 50},
    )

    theta_opt = float(result.x[0])
    alpha_opt = float(result.x[1])
    range_opt = _compute_range_single(
        v0, theta_opt, alpha_opt, omega_axial, omega_pitch,
        shell, gravity, wind_velocity=wind_velocity,
    )

    return {
        "theta_opt": theta_opt,
        "alpha_opt": alpha_opt,
        "range_opt": float(range_opt),
        "grid_theta": float(best_theta),
        "grid_alpha": float(best_alpha),
        "grid_range": float(best_range),
        "n_evaluations": n_eval + result.nfev,
        "success": result.success,
    }


def simple_projectile_range(v0, theta_deg, height, gravity=9.81267):
    """
    Compute range ignoring aerodynamics.

    Parameters
    ----------
    v0 : float — release speed [m/s]
    theta_deg : float — release angle [degrees]
    height : float — release height [m]
    gravity : float

    Returns
    -------
    float — range [m]
    """
    theta = np.radians(theta_deg)
    vx = v0 * np.cos(theta)
    vy = v0 * np.sin(theta)
    t_flight = (vy + np.sqrt(vy**2 + 2 * gravity * height)) / gravity
    return vx * t_flight
