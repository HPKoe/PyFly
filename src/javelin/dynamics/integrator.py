"""
Numerical integrators for ordinary differential equations.

Provides fixed-step (RK4, Euler) and adaptive-step (via scipy.integrate.solve_ivp)
solvers. Includes event detection for ground impact.

Extracted and generalized from OldStructure/ProcessCSV/processCVSJ.py.
"""

import numpy as np
from scipy.integrate import solve_ivp


def _is_valid(y):
    """Check if a state vector contains no NaN or inf values."""
    return not (np.any(np.isnan(y)) or np.any(np.isinf(y)))


def rk4_step(f, t, y, dt):
    """
    Single fourth-order Runge-Kutta step.

    Parameters
    ----------
    f : callable, f(t, y) → dy/dt
        Right-hand side function.
    t : float
        Current time.
    y : ndarray
        Current state.
    dt : float
        Time step.

    Returns
    -------
    y_new : ndarray
        State at t + dt.
    """
    k1 = f(t, y)
    k2 = f(t + dt / 2, y + dt * k1 / 2)
    k3 = f(t + dt / 2, y + dt * k2 / 2)
    k4 = f(t + dt, y + dt * k3)
    return y + (dt / 6) * (k1 + 2 * k2 + 2 * k3 + k4)


def integrate_rk4(f, t_span, y0, dt):
    """
    Fixed-step RK4 integration.

    Detects NaN/inf in the state and stops early if found, returning the
    valid trajectory up to that point. The caller checks the final state
    to determine whether the simulation was valid.

    Parameters
    ----------
    f : callable, f(t, y) → dy/dt
        Right-hand side function.
    t_span : tuple (t0, t_end)
        Integration time interval.
    y0 : ndarray
        Initial state.
    dt : float
        Fixed time step.

    Returns
    -------
    t : ndarray (N,)
        Time points.
    y : ndarray (N, len(y0))
        State at each time point.
    """
    t0, t_end = t_span
    n_steps = int(np.ceil((t_end - t0) / dt))
    dt_actual = (t_end - t0) / n_steps

    # Pre-allocate with generous margin; trim at the end
    t = np.zeros(n_steps + 1)
    y = np.zeros((n_steps + 1, len(y0)))
    t[0] = t0
    y[0] = y0

    for i in range(n_steps):
        y_next = rk4_step(f, t[i], y[i], dt_actual)
        if not _is_valid(y_next):
            # Stop early — invalid state detected
            return t[:i + 1], y[:i + 1]
        y[i + 1] = y_next
        t[i + 1] = t[i] + dt_actual

    return t, y


def integrate_adaptive(f, t_span, y0, method="RK45", rtol=1e-8, atol=1e-10,
                       max_step=0.01, events=None, dense_output=False):
    """
    Adaptive-step integration using scipy.integrate.solve_ivp.

    Parameters
    ----------
    f : callable, f(t, y) → dy/dt
    t_span : tuple (t0, t_end)
    y0 : ndarray
    method : str
        "RK45", "DOP853", "LSODA", etc.
    rtol, atol : float
        Relative and absolute tolerances.
    max_step : float
        Maximum allowed step size.
    events : callable or list of callable, optional
        Event functions. Event is detected when function crosses zero.
    dense_output : bool
        If True, returns a continuous solution as a callable.

    Returns
    -------
    result : OdeResult
        Same as solve_ivp output.
    """
    return solve_ivp(
        f, t_span, y0,
        method=method,
        rtol=rtol,
        atol=atol,
        max_step=max_step,
        events=events,
        dense_output=dense_output,
    )


def _failed_result(reason="unknown"):
    """Return a standard failed simulation result."""
    return {
        "t": None,
        "y": None,
        "success": False,
        "impact_time": None,
        "impact_state": None,
        "range": None,
        "failure_reason": reason,
    }


# ---------------------------------------------------------------------------
# Event functions
# ---------------------------------------------------------------------------

def ground_impact_event(t, y):
    """
    Event function: detects when y-position crosses zero (ground impact).

    The integration stops when y ≤ 0 (the javelin hits the ground).

    Parameters
    ----------
    t : float
        Time (unused).
    y : ndarray
        State vector. Assumes y[1] is the vertical coordinate.

    Returns
    -------
    float
        Vertical position. Event triggers at zero crossing (decreasing).
    """
    return y[1]


ground_impact_event.terminal = True
ground_impact_event.direction = -1


# ---------------------------------------------------------------------------
# Flight path integrator (convenience wrapper)
# ---------------------------------------------------------------------------

def simulate_flight(rhs_func, y0, dt=0.001, t_max=10.0, method="rk4",
                    rtol=1e-8, atol=1e-10, events=None):
    """
    Simulate javelin flight from release to ground impact.

    Parameters
    ----------
    rhs_func : callable, f(t, y) → dy/dt
    y0 : ndarray (13,)
        Initial state at release.
    dt : float
        Time step for fixed-step methods (ignored for adaptive).
    t_max : float
        Maximum simulation time [s].
    method : str
        "rk4" for fixed-step RK4, or any solve_ivp method name.
    rtol, atol : float
        Tolerance for adaptive methods.
    events : list, optional
        Additional events besides ground impact.

    Returns
    -------
    result : dict
        With keys: t, y, success, impact_time, impact_state, range
    """
    if events is None:
        evts = [ground_impact_event]
    else:
        evts = list(events) + [ground_impact_event]

    if method.lower() == "rk4":
        if dt is None:
            dt = 0.001
        n_steps = int(np.ceil(t_max / dt))
        t_span = (0.0, min(t_max, n_steps * dt))
        t_out, y_out = integrate_rk4(rhs_func, t_span, y0, dt)

        # Validate final state: reject NaN/inf or unphysical speeds
        if len(y_out) == 0:
            return _failed_result("empty trajectory")
        # Check if the trajectory was truncated (didn't reach full steps)
        expected_len = n_steps + 1
        if len(y_out) < expected_len:
            return _failed_result("invalid state (NaN/inf)")
        last_state = y_out[-1]
        if not _is_valid(last_state):
            return _failed_result("invalid state (NaN/inf)")
        speed = np.linalg.norm(last_state[3:6]) if len(last_state) > 3 else 0.0
        if speed > 100.0:
            return _failed_result(f"unphysical speed: {speed:.1f} m/s")

        # Find ground impact
        y_pos = y_out[:, 1]
        impact_idx = np.where(y_pos <= 0)[0]
        if len(impact_idx) > 0:
            idx = impact_idx[0]
            # Linear interpolation to exact ground impact
            if idx > 0:
                y0_pos = y_pos[idx - 1]
                y1_pos = y_pos[idx]
                frac = y0_pos / (y0_pos - y1_pos)
                t_impact = t_out[idx - 1] + frac * (t_out[idx] - t_out[idx - 1])
                y_impact = y_out[idx - 1] + frac * (y_out[idx] - y_out[idx - 1])
            else:
                t_impact = t_out[0]
                y_impact = y_out[0]
            range_val = y_impact[0]
            return {
                "t": t_out[:idx + 1],
                "y": y_out[:idx + 1],
                "success": True,
                "impact_time": t_impact,
                "impact_state": y_impact,
                "range": range_val,
            }
        else:
            return {
                "t": t_out,
                "y": y_out,
                "success": False,
                "impact_time": None,
                "impact_state": None,
                "range": None,
                "failure_reason": "no ground impact detected",
            }
    else:
        result = integrate_adaptive(
            rhs_func, (0.0, t_max), y0,
            method=method, rtol=rtol, atol=atol, max_step=dt or 0.01,
            events=evts,
        )
        if result.success and result.t_events is not None:
            impact_times = result.t_events[-1]  # last event = ground impact
            if len(impact_times) > 0:
                t_impact = impact_times[0]
                y_impact = result.y[:, -1]
                range_val = y_impact[0]
            else:
                t_impact = result.t[-1]
                y_impact = result.y[:, -1]
                range_val = y_impact[0]
        else:
            t_impact = result.t[-1] if len(result.t) > 0 else None
            y_impact = result.y[:, -1] if result.y.size > 0 else None
            range_val = y_impact[0] if y_impact is not None else None

        failure_reason = None
        if not result.success:
            failure_reason = str(result.message) if result.message else "adaptive solver failed"

        return {
            "t": result.t,
            "y": result.y.T if result.y.ndim > 1 else result.y,
            "success": result.success,
            "impact_time": t_impact,
            "impact_state": y_impact,
            "range": range_val,
            "failure_reason": failure_reason,
        }
