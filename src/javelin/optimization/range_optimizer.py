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
from javelin.physics.params import RHO_AIR, REFERENCE_AREA, RELEASE_HEIGHT, THETA_BOUNDS, ALPHA_BOUNDS, GRID_THETA_STEP, GRID_ALPHA_STEP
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


from javelin.dynamics.flight import simulate_release


_DT = 0.02                  # [s] step for the search without spin
_MAX_SPIN_PER_STEP = 0.25   # [rad] RK4 needs a small turn per step


def _time_step(omega_axial, dt=_DT):
    """Largest step up to ``dt`` that still resolves the axial spin."""
    return min(dt, _MAX_SPIN_PER_STEP / max(abs(omega_axial), 1e-12))


def _compute_range_single(v0, theta_deg, alpha_deg, omega_axial, omega_pitch,
                           shell, gravity, wind_velocity=None,
                           drag_coeff_func=None, lift_coeff_func=None,
                           release_height=RELEASE_HEIGHT):
    """Run 6-DOF flight using simulate_release and return range [m]. Returns -1 for failed or invalid flights."""
    try:
        if v0 <= 0 or theta_deg <= 0 or theta_deg >= 90:
            return -1.0

        result = simulate_release(
            v0, theta_deg, alpha_deg, release_height=release_height,
            omega_axial=omega_axial, omega_pitch=omega_pitch,
            wind_velocity=wind_velocity,
            dt=_time_step(omega_axial), t_max=10.0, ground_reference="tip", gravity=gravity,
            shell=shell,
            drag_coeff_func=drag_coeff_func, lift_coeff_func=lift_coeff_func,
        )
        if result["out_of_validity"]:
            return -1.0
        r = result.get("tip_distance")
        return r if r is not None and r > 0 else -1.0
    except (ArithmeticError, np.linalg.LinAlgError):   # numerical breakdown only
        return -1.0


def _grid(bounds, step):
    """Grid from the lower to the upper bound; both ends are included."""
    lo, hi = bounds
    grid = np.arange(lo, hi, step)
    return np.append(grid, hi) if hi - grid[-1] > 1e-9 else grid


def maximize_range(v0, shell=None, gravity=9.81267,
                   theta_bounds=THETA_BOUNDS, alpha_bounds=ALPHA_BOUNDS,
                   omega_axial=0.0, omega_pitch=0.0,
                   wind_velocity=None,
                   grid_theta_step=GRID_THETA_STEP, grid_alpha_step=GRID_ALPHA_STEP,
                   drag_coeff_func=None, lift_coeff_func=None,
                   release_height=RELEASE_HEIGHT):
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
    omega_pitch : float — initial pitch rate [rad/s], positive = nose rising.
    wind_velocity : array_like (3,), optional — wind in world [m/s].
    grid_theta_step : float — grid step for theta [degrees].
    grid_alpha_step : float — grid step for alpha [degrees].
    drag_coeff_func, lift_coeff_func : callable, optional
        Aerodynamic coefficient overrides forwarded to ``simulate_release``
        (e.g. the women's polynomials; default: men's coefficients).
    release_height : float — COM height at release [m].

    Returns
    -------
    dict with keys: theta_opt, alpha_opt, range_opt, success,
                    grid_range (max from grid), n_evaluations.
    """
    if shell is None:
        shell = _DEFAULT_SHELL

    # --- Grid search ---
    theta_grid = _grid(theta_bounds, grid_theta_step)
    alpha_grid = _grid(alpha_bounds, grid_alpha_step)

    best_range = -1.0
    best_theta = theta_bounds[0]
    best_alpha = alpha_bounds[0]
    n_eval = 0

    for theta in theta_grid:
        for alpha in alpha_grid:
            r = _compute_range_single(
                v0, theta, alpha, omega_axial, omega_pitch,
                shell, gravity, wind_velocity=wind_velocity,
                drag_coeff_func=drag_coeff_func, lift_coeff_func=lift_coeff_func,
                release_height=release_height,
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
            drag_coeff_func=drag_coeff_func, lift_coeff_func=lift_coeff_func,
            release_height=release_height,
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
        drag_coeff_func=drag_coeff_func, lift_coeff_func=lift_coeff_func,
        release_height=release_height,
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
