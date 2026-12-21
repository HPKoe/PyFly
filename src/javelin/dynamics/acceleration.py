"""
Acceleration phase model for the javelin throw.

Extracted from OldStructure/ProcessCSV/processCVSJ.py.
Implements the three-regime acceleration model:
    Regime 1 (T1 → Ts): linear growth
    Regime 2 (Ts → Tp): exponential growth
    Regime 3 (Tp → T2): polynomial decay

T1 = start of acceleration
Ts = transition from linear to exponential
Tp = peak acceleration time
T2 = release time
"""

import numpy as np
from scipy.optimize import curve_fit

from javelin.physics.params import GRAVITY


def acceleration_model(t, a0, Ts, n, T1, Tp, T2, a_max):
    """
    Three-regime acceleration model.

    Parameters
    ----------
    t : array_like
        Evaluation times [s].
    a0 : float
        Initial acceleration magnitude [m/s²].
    Ts : float
        Transition time (linear → exponential) [s].
    n : float
        Decay exponent (regime 3).
    T1, Tp, T2 : float
        Start, peak, and end times [s].
    a_max : float
        Peak acceleration [m/s²].

    Returns
    -------
    a : ndarray
        Acceleration [m/s²] at each time t.
    """
    t = np.asarray(t, dtype=float)
    a = np.full_like(t, np.nan)

    mask1 = (t >= T1) & (t < Ts)
    mask2 = (t >= Ts) & (t < Tp)
    mask3 = (t >= Tp) & (t <= T2)

    a[mask1] = a0 * (t[mask1] - T1) / (Ts - T1)

    alpha = np.log(a_max / max(abs(a0), 1e-15)) / max(Tp - Ts, 1e-15)
    a[mask2] = a0 * np.exp(alpha * (t[mask2] - Ts))

    delta_t = max(T2 - Tp, 1e-15)
    a[mask3] = a_max * (1 - ((t[mask3] - Tp) / delta_t) ** n)

    np.clip(a, None, a_max, out=a)
    return a


def fit_acceleration_model(t_data, a_data, T1, Tp, T2, a_max):
    """
    Fit the three-regime acceleration model to data.

    Parameters
    ----------
    t_data : ndarray
        Time points [s].
    a_data : ndarray
        Acceleration values [m/s²].
    T1, Tp, T2 : float
        Start, peak, end times [s].
    a_max : float
        Peak acceleration [m/s²].

    Returns
    -------
    params : dict
        Fitted parameters: a0, Ts, n, alpha.
    """
    def _model(t, a0, Ts, n):
        return acceleration_model(t, a0, Ts, n, T1, Tp, T2, a_max)

    params_guess = [a_max * 0.15, (T1 + Tp) * 0.5, 4.0]
    bounds = ([0, T1 + 1e-6, 0.1], [a_max, Tp - 1e-6, 10])   # T1 < Ts < Tp

    t_dense = np.linspace(T1, T2, 500)
    a_interp = np.interp(t_dense, t_data, a_data)

    try:
        popt, _ = curve_fit(_model, t_dense, a_interp,
                            p0=params_guess, bounds=bounds)
        a0, Ts, n = popt
        alpha = np.log(a_max / max(abs(a0), 1e-15)) / max(Tp - Ts, 1e-15)
        return {"a0": a0, "Ts": Ts, "n": n, "alpha": alpha}
    except Exception as e:
        raise RuntimeError(f"Acceleration model fit failed: {e}")


def compute_energy_transfer(mass, v_start, v_end, delta_height, gravity=GRAVITY):
    """
    Compute kinetic and potential energy transfer during acceleration.

    Parameters
    ----------
    mass : float [kg]
    v_start, v_end : float [m/s]
    delta_height : float [m] — positive if COM rises

    Returns
    -------
    dE_k : float — change in kinetic energy [J]
    dE_p : float — change in potential energy [J]
    total : float — total mechanical work [J]
    """
    dE_k = 0.5 * mass * (v_end**2 - v_start**2)
    dE_p = mass * gravity * delta_height
    return dE_k, dE_p, dE_k + dE_p


def compute_launch_parameters(t, pos, vel, T2):
    """
    Extract launch parameters at release time T2.

    Parameters
    ----------
    t : ndarray — time points [s]
    pos : ndarray (N, 3) — position [m]
    vel : ndarray (N, 3) — velocity [m/s]
    T2 : float — release time [s]

    Returns
    -------
    dict with keys: v0, vx, vy, vz, theta, speed, height
    """
    vx = np.interp(T2, t, vel[:, 0])
    vy = np.interp(T2, t, vel[:, 1])
    vz = np.interp(T2, t, vel[:, 2])
    speed = np.sqrt(vx**2 + vy**2 + vz**2)

    theta = np.degrees(np.arcsin(vy / max(speed, 1e-15)))
    height = np.interp(T2, t, pos[:, 1])

    return {
        "v0": speed,
        "vx": vx,
        "vy": vy,
        "vz": vz,
        "theta": theta,
        "speed": speed,
        "height": height,
    }
