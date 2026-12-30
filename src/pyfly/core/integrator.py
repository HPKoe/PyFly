"""
Numerical integrators for ordinary differential equations.

Provides fixed-step (RK4, Euler) and adaptive-step (via scipy.integrate.solve_ivp)
solvers. Includes event detection for ground impact.

Extracted and generalized from Doc/archive/OldStructure/ProcessCSV/processCVSJ.py.
"""

import numpy as np
from scipy.integrate import solve_ivp


def _is_valid(y):
    """Check if a state vector contains no NaN or inf values."""
    return bool(np.isfinite(y).all())


def rk4_step(f, t, y, dt):
    """
    Single fourth-order Runge-Kutta step.

    Parameters
    ----------
    f : callable, f(t, y) → dy/dt
    t : float
    y : ndarray
    dt : float

    Returns
    -------
    y_new : ndarray
    """
    k1 = f(t, y)
    k2 = f(t + dt / 2, y + dt * k1 / 2)
    k3 = f(t + dt / 2, y + dt * k2 / 2)
    k4 = f(t + dt, y + dt * k3)
    return y + (dt / 6) * (k1 + 2 * k2 + 2 * k3 + k4)


def integrate_rk4(f, t_span, y0, dt, ground_check_func=None):
    """
    Fixed-step RK4 integration with optional per-step ground contact check.

    Parameters
    ----------
    f : callable, f(t, y) → dy/dt
    t_span : tuple (t0, t_end)
    y0 : ndarray
    dt : float
    ground_check_func : callable, optional
        Function ``state -> bool`` returning True on ground impact.
        When provided, the loop stops at the first step where ground is
        reached.

    Returns
    -------
    t, y : ndarray
    """
    t0, t_end = t_span
    n_steps = int(np.ceil((t_end - t0) / dt))
    dt_actual = (t_end - t0) / n_steps

    t = np.zeros(n_steps + 1)
    y = np.zeros((n_steps + 1, len(y0)))
    t[0] = t0
    y[0] = y0

    for i in range(n_steps):
        y_next = rk4_step(f, t[i], y[i], dt_actual)
        if not _is_valid(y_next):
            return t[:i + 1], y[:i + 1]
        y[i + 1] = y_next
        t[i + 1] = t[i] + dt_actual
        if ground_check_func is not None and ground_check_func(y_next):
            return t[:i + 2], y[:i + 2]

    return t, y


def integrate_adaptive(f, t_span, y0, method="RK45", rtol=1e-8, atol=1e-10,
                       max_step=0.01, events=None, dense_output=False):
    """Adaptive-step integration using scipy.integrate.solve_ivp."""
    return solve_ivp(
        f, t_span, y0,
        method=method,
        rtol=rtol,
        atol=atol,
        max_step=max_step,
        events=events,
        dense_output=dense_output,
    )


# ---------------------------------------------------------------------------
# Event functions
# ---------------------------------------------------------------------------

def ground_impact_event(t, y):
    """Event: y[1] = 0 (COM height). Terminal, negative direction."""
    return y[1]


ground_impact_event.terminal = True
ground_impact_event.direction = -1


def clearance_event(clearance):
    """Event for the adaptive solvers: the lowest point reaches the ground.

    ``clearance(state)`` is the height of the lowest point of the body [m].
    """
    def event(t, y):
        return clearance(y)

    event.terminal = True
    event.direction = -1
    return event


# ---------------------------------------------------------------------------
# Flight path integrator (convenience wrapper)
# ---------------------------------------------------------------------------

def simulate_flight(rhs_func, y0, dt=0.001, t_max=10.0, method="rk4",
                    rtol=1e-8, atol=1e-10, events=None, clearance=None):
    """
    Simulate a flight from release to ground impact.

    Parameters
    ----------
    rhs_func : callable, f(t, y) → dy/dt
    y0 : ndarray (13,)
    dt : float
    t_max : float
    method : str
        ``"rk4"`` for fixed-step RK4, or any solve_ivp method name.
    rtol, atol : float
    events : list, optional
        Additional solve_ivp events, adaptive methods only.  A terminal event
        ends the flight but does not count as a ground impact.
    clearance : callable, optional
        ``f(state) -> float``: height of the lowest point of the body above
        the ground [m].  Default: height of the centre of mass.

    Returns
    -------
    result : dict
        Keys: t, y, success, impact_time, impact_state, range and, for
        failures, failure_reason.  ``success`` means that the body reached
        the ground.  ``t`` and ``y`` end with the first step below the
        ground; the impact values are interpolated to the contact.
    """
    if clearance is None:
        ground_event = ground_impact_event

        def clearance(state):
            return float(state[1])
    else:
        ground_event = clearance_event(clearance)

    if method.lower() == "rk4":
        if events:
            raise ValueError("events are only supported by the adaptive methods")
        dt = 0.001 if dt is None else dt
        t_out, y_out = integrate_rk4(rhs_func, (0.0, t_max), y0, dt,
                                     ground_check_func=lambda s: clearance(s) <= 0)
        if len(y_out) > 1 and clearance(y_out[-1]) <= 0:
            before, after = clearance(y_out[-2]), clearance(y_out[-1])
            part = before / (before - after) if before > 0 else 0.0
            y_impact = y_out[-2] + part * (y_out[-1] - y_out[-2])
            return {
                "t": t_out,
                "y": y_out,
                "success": True,
                "impact_time": t_out[-2] + part * (t_out[-1] - t_out[-2]),
                "impact_state": y_impact,
                "range": float(y_impact[0]),
            }
        # integrate_rk4 stops early only when a step turns NaN or infinite.
        aborted = t_out[-1] < t_max - 0.5 * dt
        return {
            "t": t_out,
            "y": y_out,
            "success": False,
            "impact_time": None,
            "impact_state": None,
            "range": None,
            "failure_reason": ("invalid state (NaN/inf)" if aborted
                               else "no ground impact detected"),
        }

    result = integrate_adaptive(
        rhs_func, (0.0, t_max), y0,
        method=method, rtol=rtol, atol=atol, max_step=dt or 0.01,
        events=[*(events or []), ground_event],
    )
    out = {
        "t": result.t,
        "y": result.y.T,
        "success": False,
        "impact_time": None,
        "impact_state": None,
        "range": None,
        "failure_reason": None,
    }
    # The ground event is always the last one in the list.
    if result.success and len(result.t_events[-1]) > 0:
        y_impact = result.y_events[-1][0]
        out.update({
            "success": True,
            "impact_time": float(result.t_events[-1][0]),
            "impact_state": y_impact,
            "range": float(y_impact[0]),
        })
    elif not result.success:
        out["failure_reason"] = str(result.message) or "adaptive solver failed"
    elif result.status == 1:
        out["failure_reason"] = "stopped by a caller event before ground impact"
    else:
        out["failure_reason"] = "no ground impact detected"
    return out
