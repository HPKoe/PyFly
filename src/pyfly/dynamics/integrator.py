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
    """Event: y[1] = 0 (COM height). Terminal, negative direction."""
    return y[1]


ground_impact_event.terminal = True
ground_impact_event.direction = -1


def tip_tail_ground_event(com_from_tip, length):
    """
    Create a ground-contact event that fires when the tip **or** the tail of
    the javelin reaches y=0.

    Parameters
    ----------
    com_from_tip : float
    length : float

    Returns
    -------
    callable
    """
    def event(t, y):
        q = y[6:10]
        qn = np.linalg.norm(q)
        if qn < 1e-15:
            return y[1]
        q = q / qn
        x, yc, z, w = q[0], q[1], q[2], q[3]
        z_y = 2 * (yc * z - x * w)
        tip_y = y[1] + com_from_tip * z_y
        tail_y = y[1] - (length - com_from_tip) * z_y
        return float(min(tip_y, tail_y))

    event.terminal = True
    event.direction = -1
    return event


# ---------------------------------------------------------------------------
# Ground-check helper for RK4 loop
# ---------------------------------------------------------------------------

def _ground_check_func(com_from_tip, length):
    """Create a ground-check callback for the RK4 loop."""
    if com_from_tip is not None and length is not None:
        def check(state):
            return _tip_tail_y(state, com_from_tip, length) <= 0
        return check
    else:
        def check(state):
            return state[1] <= 0
        return check


# ---------------------------------------------------------------------------
# Flight path integrator (convenience wrapper)
# ---------------------------------------------------------------------------

def simulate_flight(rhs_func, y0, dt=0.001, t_max=10.0, method="rk4",
                    rtol=1e-8, atol=1e-10, events=None,
                    com_from_tip=None, length=None):
    """
    Simulate javelin flight from release to ground impact.

    When ``com_from_tip`` and ``length`` are provided, the geometry-aware
    tip/tail-ground detection is used in the RK4 loop, stopping at the
    first ground contact.  Otherwise the COM-height-only check is used.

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
    com_from_tip : float, optional
    length : float, optional

    Returns
    -------
    result : dict
        Keys: t, y, success, impact_time, impact_state, range and, for
        failures, failure_reason.  ``success`` means that the javelin
        reached the ground.
    """
    if events is None:
        evts = []
    else:
        evts = list(events)

    if com_from_tip is not None and length is not None:
        evts.append(tip_tail_ground_event(com_from_tip, length))
    else:
        evts.append(ground_impact_event)

    if method.lower() == "rk4":
        if events:
            raise ValueError("events are only supported by the adaptive methods")
        if dt is None:
            dt = 0.001
        n_steps = int(np.ceil(t_max / dt))
        t_span = (0.0, min(t_max, n_steps * dt))
        ground_check = _ground_check_func(com_from_tip, length)
        t_out, y_out = integrate_rk4(rhs_func, t_span, y0, dt,
                                     ground_check_func=ground_check)

        if len(y_out) == 0:
            return _failed_result("empty trajectory")
        last_state = y_out[-1]
        if not _is_valid(last_state):
            return _failed_result("invalid state (NaN/inf)")

        # Find ground impact in the output trajectory.
        if com_from_tip is not None and length is not None:
            eff_y = np.asarray([_tip_tail_y(r, com_from_tip, length)
                                for r in y_out])
        else:
            eff_y = y_out[:, 1]

        impact_idx = np.where(eff_y <= 0)[0]
        if len(impact_idx) > 0:
            idx = impact_idx[0]
            if idx > 0:
                y0_pos = float(eff_y[idx - 1])
                y1_pos = float(eff_y[idx])
                frac = y0_pos / (y0_pos - y1_pos)
                t_impact = t_out[idx - 1] + frac * (t_out[idx] - t_out[idx - 1])
                y_impact = y_out[idx - 1] + frac * (y_out[idx] - y_out[idx - 1])
            else:
                t_impact = t_out[0]
                y_impact = y_out[0]
            return {
                "t": t_out[:idx + 1],
                "y": y_out[:idx + 1],
                "success": True,
                "impact_time": t_impact,
                "impact_state": y_impact,
                "range": float(y_impact[0]),
            }
        else:
            # integrate_rk4 stops early only when a step turns NaN or infinite.
            aborted = t_out[-1] < t_span[1] - 0.5 * dt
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
    else:
        result = integrate_adaptive(
            rhs_func, (0.0, t_max), y0,
            method=method, rtol=rtol, atol=atol, max_step=dt or 0.01,
            events=evts,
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


def _tip_tail_y(state_row, com_from_tip, length):
    """
    Minimum of tip and tail y-coordinate for a state row.
    """
    q = state_row[6:10]
    qn = np.linalg.norm(q)
    if qn < 1e-15:
        return state_row[1]
    q = q / qn
    x, yc, z, w = q[0], q[1], q[2], q[3]
    z_y = 2 * (yc * z - x * w)
    tip_y = state_row[1] + com_from_tip * z_y
    tail_y = state_row[1] - (length - com_from_tip) * z_y
    return float(min(tip_y, tail_y))