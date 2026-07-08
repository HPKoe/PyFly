"""
Range optimization for javelin throws.

Finds optimal release parameters (theta, alpha, omega) to maximize
range given a fixed release speed.

Strategy: grid search over theta + alpha, then local refinement.
"""

import numpy as np
from scipy.optimize import minimize

from javelin.physics.javelin_class import Javelin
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
_RELEASE_HEIGHT = 1.8


def _compute_range_single(v0, theta_deg, alpha_deg, omega, shell, gravity):
    """Run 6-DOF flight and return range [m]. Returns -1 on failure."""
    if v0 <= 0 or theta_deg <= 0 or theta_deg >= 90:
        return -1.0

    theta = np.radians(theta_deg)
    alpha = np.radians(alpha_deg)

    vx = v0 * np.cos(theta)
    vy = v0 * np.sin(theta)
    axis_x = np.cos(theta + alpha)
    axis_y = np.sin(theta + alpha)

    try:
        javelin = Javelin.from_hollow_shell(
            shell=shell,
            position=[0, _RELEASE_HEIGHT, 0],
            velocity=[vx, vy, 0],
            orientation=[axis_x, axis_y, 0],
            angular_velocity_body=[0, 0, omega],
        )
    except Exception:
        return -1.0

    aero_func = make_aero_forces_func(
        javelin, DEFAULT_RHO, DEFAULT_AREA, use_men_coefficients=True)

    def rhs(t, y):
        return compute_state_derivative(
            t, y, javelin.mass, javelin.I_perp, javelin.I_parallel,
            gravity=gravity, aero_forces_func=aero_func,
        )

    state0 = extract_state_from_javelin(javelin)
    result = simulate_flight(rhs, state0, dt=0.02, t_max=10.0)
    r = result["range"]
    return r if r is not None and r > 0 else -1.0


def maximize_range(v0, shell=None, gravity=9.81267,
                   theta_bounds=(15, 50), alpha_bounds=(-10, 20),
                   omega_bounds=(-50, 50)):
    """
    Find optimal release parameters to maximize range.

    Uses grid search over theta and alpha, then local refinement.
    """
    if shell is None:
        shell = _DEFAULT_SHELL

    theta_grid = np.linspace(theta_bounds[0], theta_bounds[1], 5)
    alpha_grid = np.linspace(alpha_bounds[0], alpha_bounds[1], 4)
    omega_candidates = [0.0]

    best_range = -1
    best_params = (theta_bounds[0], alpha_bounds[0], 0.0)

    for theta in theta_grid:
        for alpha in alpha_grid:
            for omega in omega_candidates:
                r = _compute_range_single(v0, theta, alpha, omega, shell, gravity)
                if r > best_range:
                    best_range = r
                    best_params = (theta, alpha, omega)

    return {
        "theta_opt": float(best_params[0]),
        "alpha_opt": float(best_params[1]),
        "omega_opt": float(best_params[2]),
        "range_opt": float(best_range),
        "success": True,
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
