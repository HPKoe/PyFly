"""
Flexibility corrections for javelin aeroelasticity during flight.

Placeholder module. Javelins exhibit bending oscillations at high
launch speeds which can modify the effective angle of attack and
increase drag. This effect is modeled as an incremental drag
coefficient C_D_flex proportional to bending amplitude squared.

Current implementation: stub — returns C_D_flex = 0.
"""

import numpy as np


def compute_flexibility_drag_increment(bending_amplitude, frequency=0.0):
    """
    Estimate the drag increment due to javelin bending oscillations.

    Parameters
    ----------
    bending_amplitude : float
        Peak-to-peak bending amplitude at the tip [m].
    frequency : float
        First bending mode frequency [Hz].

    Returns
    -------
    delta_Cd : float
        Incremental drag coefficient (dimensionless).
    """
    return 0.0


def flexibility_correction_factor(javelin, airspeed):
    """
    Compute total drag correction factor (1 + delta_Cd / Cd_base).

    Parameters
    ----------
    javelin : Javelin
    airspeed : float [m/s]

    Returns
    -------
    factor : float
        Drag multiplier (1.0 = no correction).
    """
    return 1.0
