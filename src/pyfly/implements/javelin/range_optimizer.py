"""
Range optimization for javelin throws.

Finds optimal release parameters (theta, alpha) to maximize
range given a fixed release speed and optional wind.

Strategy: grid search over theta + alpha, then Nelder-Mead from the best
separate grid points.  Range has millimetre ripple from the time stepping, so
gradient-based methods stall; Nelder-Mead does not need a slope.
"""

import numpy as np
from scipy.optimize import minimize

from pyfly.implements.javelin.flight import simulate_release
from pyfly.implements.javelin.params import (
    ALPHA_BOUNDS, GRAVITY, GRID_ALPHA_STEP, GRID_THETA_STEP, RELEASE_HEIGHT,
    THETA_BOUNDS,
)

_DT = 0.02                  # [s] step for the grid search without spin
_DT_REFINE = 0.005          # [s] step for the refinement and the result
_N_STARTS = 3               # refinements from different grid points
_MAX_SPIN_PER_STEP = 0.25   # [rad] RK4 needs a small turn per step


def _time_step(omega_axial, dt=_DT):
    """Largest step up to ``dt`` that still resolves the axial spin."""
    return min(dt, _MAX_SPIN_PER_STEP / max(abs(omega_axial), 1e-12))


def _compute_range_single(v0, theta_deg, alpha_deg, omega_axial, omega_pitch,
                           shell, gravity, wind_velocity=None,
                           drag_coeff_func=None, lift_coeff_func=None,
                           release_height=RELEASE_HEIGHT, dt=_DT,
                           model=None, speed_per_degree=0.0, env=None,
                           sideslip_deg=0.0):
    """Run 6-DOF flight using simulate_release and return range [m]. Returns -1 for failed or invalid flights."""
    try:
        v0 = release_speed(v0, theta_deg, speed_per_degree)
        if v0 <= 0 or theta_deg <= 0 or theta_deg >= 90:
            return -1.0

        result = simulate_release(
            v0, theta_deg, alpha_deg, release_height=release_height,
            model=model, air_density=None if env is None else env.air_density,
            omega_axial=omega_axial, omega_pitch=omega_pitch,
            wind_velocity=wind_velocity,
            dt=_time_step(omega_axial, dt), t_max=10.0, ground_reference="tip", gravity=gravity,
            shell=shell,
            drag_coeff_func=drag_coeff_func, lift_coeff_func=lift_coeff_func,
            sideslip_deg=sideslip_deg,
        )
        if result["out_of_validity"]:
            return -1.0
        r = result.get("tip_distance")
        return r if r is not None and r > 0 else -1.0
    except (ArithmeticError, np.linalg.LinAlgError):   # numerical breakdown only
        return -1.0


#: Release angle at which ``v0`` is reached when the speed depends on the angle.
SPEED_REFERENCE_ANGLE = 35.0
#: Measured loss of release speed per degree (Red & Zogaib 1977, as used by
#: Hubbard & Alaways 1987) [m/s per deg].  Not applied by default.
RED_ZOGAIB_SPEED_PER_DEGREE = 0.127


def release_speed(v0, theta_deg, speed_per_degree=0.0):
    """Release speed at angle ``theta``: ``v0 - k (theta - 35 deg)``.

    Athletes throw slower at steeper angles; ``k = 0`` keeps the speed fixed.
    """
    return v0 - speed_per_degree * (theta_deg - SPEED_REFERENCE_ANGLE)


def _grid(bounds, step):
    """Grid from the lower to the upper bound; both ends are included."""
    lo, hi = bounds
    grid = np.arange(lo, hi, step)
    return np.append(grid, hi) if hi - grid[-1] > 1e-9 else grid


def _separate_best(points, steps, n):
    """Best ``n`` points ``(range, theta, alpha)`` more than two cells apart."""
    chosen = []
    for p in sorted(points, reverse=True):
        if all(abs(p[1] - c[1]) > 2 * steps[0] or abs(p[2] - c[2]) > 2 * steps[1]
               for c in chosen):
            chosen.append(p)
            if len(chosen) == n:
                break
    return chosen


def _start_simplex(x0, bounds, steps):
    """Triangle of half a grid cell that points into the allowed area."""
    simplex = np.tile(np.asarray(x0, dtype=float), (3, 1))
    for i, ((lo, hi), step) in enumerate(zip(bounds, steps)):
        size = 0.5 * min(step, hi - lo)
        simplex[i + 1, i] += size if x0[i] + size <= hi else -size
    return simplex


def maximize_range(v0, shell=None, gravity=GRAVITY,
                   theta_bounds=THETA_BOUNDS, alpha_bounds=ALPHA_BOUNDS,
                   omega_axial=0.0, omega_pitch=0.0,
                   wind_velocity=None,
                   grid_theta_step=GRID_THETA_STEP, grid_alpha_step=GRID_ALPHA_STEP,
                   drag_coeff_func=None, lift_coeff_func=None,
                   release_height=RELEASE_HEIGHT, model=None,
                   speed_per_degree=0.0, sideslip_deg=0.0):
    """
    Find optimal release parameters to maximize range.

    Performs a grid search over theta and alpha, then local refinement
    with Nelder-Mead from the best separate grid points. Supports arbitrary
    wind and initial angular velocity.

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
    model : str, optional — aerodynamic model, see
        :mod:`pyfly.implements.javelin.models`; default as in :func:`javelin`.
    speed_per_degree : float — release speed falls by this much per degree
        above 35° (rises below), see :func:`release_speed`; 0 keeps ``v0``.
    sideslip_deg : float — fixed yaw angle at release [degrees], see
        :func:`~pyfly.implements.javelin.flight.simulate_release`.

    Returns
    -------
    dict with keys: theta_opt, alpha_opt, range_opt, grid_theta, grid_alpha,
        grid_range (best grid point, same time step as range_opt),
        n_evaluations, success.  ``range_opt`` is never below ``grid_range``;
        ``success`` is False when no valid flight was found.
    """
    # --- Grid search ---
    theta_grid = _grid(theta_bounds, grid_theta_step)
    alpha_grid = _grid(alpha_bounds, grid_alpha_step)

    n_eval = 0

    def flight_range(theta, alpha, dt):
        nonlocal n_eval
        n_eval += 1
        return _compute_range_single(
            v0, theta, alpha, omega_axial, omega_pitch,
            shell, gravity, wind_velocity=wind_velocity,
            drag_coeff_func=drag_coeff_func, lift_coeff_func=lift_coeff_func,
            release_height=release_height, dt=dt, model=model,
            speed_per_degree=speed_per_degree, sideslip_deg=sideslip_deg,
        )

    points = [(flight_range(theta, alpha, _DT), float(theta), float(alpha))
              for theta in theta_grid for alpha in alpha_grid]
    steps = (grid_theta_step, grid_alpha_step)
    starts = _separate_best([p for p in points if p[0] > 0], steps, _N_STARTS)
    if not starts:
        nan = float("nan")
        return {
            "theta_opt": nan, "alpha_opt": nan, "range_opt": nan,
            "grid_theta": nan, "grid_alpha": nan, "grid_range": nan,
            "n_evaluations": n_eval, "success": False,
        }

    # --- Local refinement ---
    bounds = [theta_bounds, alpha_bounds]

    def objective(x):
        r = flight_range(x[0], x[1], _DT_REFINE)
        return -r if r > 0 else 1e9

    grid_best = max((flight_range(th, al, _DT_REFINE), th, al)
                    for _, th, al in starts)
    best = grid_best
    converged = False
    for _, theta, alpha in starts:
        res = minimize(
            objective, x0=[theta, alpha], method="Nelder-Mead", bounds=bounds,
            options={"initial_simplex": _start_simplex([theta, alpha], bounds, steps),
                     "xatol": 0.01, "fatol": 1e-4, "maxiter": 200},
        )
        converged = converged or bool(res.success)
        best = max(best, (float(-res.fun), float(res.x[0]), float(res.x[1])))

    return {
        "theta_opt": best[1],
        "alpha_opt": best[2],
        "range_opt": float(best[0]),
        "grid_theta": grid_best[1],
        "grid_alpha": grid_best[2],
        "grid_range": float(grid_best[0]),
        "n_evaluations": n_eval,
        "success": converged and best[0] > 0,
    }


def simple_projectile_range(v0, theta_deg, height, gravity=GRAVITY):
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
