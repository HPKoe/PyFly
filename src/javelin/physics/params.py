"""
Central configuration parameters for the Javelin Dynamics Suite.

Single source of truth for all physical constants, release conditions,
and simulation settings. Every script, figure, and manuscript table
should import from here rather than hardcoding values.

Conventions
-----------
- Coordinate system: X = horizontal throw direction, Y = vertical (up), Z = lateral (right).
- Body frame: z = longitudinal axis (COM → front tip), x, y = lateral.
- Wind direction: 0° = headwind (blowing towards thrower), 90° = crosswind from right.
- Angle of attack α: angle between javelin axis (ẑ_b) and relative air velocity.
- Release angle θ: elevation of COM velocity vector above horizontal.
- Attitude angle ϑ: elevation of javelin axis above horizontal.
- d_CP = x_CP - x_COM, positive when CP is aft (behind) COM.
  In body frame this is a negative z coordinate.

References
----------
- World Athletics (2024) Competition Rules, C3.1–C3.4.
- Best et al. (1995) "Optimal Javelin Release", J. Applied Biomechanics.
"""

import numpy as np
from javelin.geometry.segments import mens_competition_javelin
from javelin.geometry.hollow_shell import JavelinHollowShell

# ---------------------------------------------------------------------------
# Physical constants
# ---------------------------------------------------------------------------
GRAVITY = 9.81267          # Local gravitational acceleration [m/s²]
RHO_AIR = 1.18             # Air density at 25 °C [kg/m³]
REFERENCE_AREA = 0.04725   # Reference cross-sectional area [m²] (legacy value)

# ---------------------------------------------------------------------------
# Javelin geometry (from hollow shell model)
# ---------------------------------------------------------------------------
_DEFAULT_SHELL = JavelinHollowShell(mens_competition_javelin())

MASS = _DEFAULT_SHELL.mass                # ≈ 0.801 kg
LENGTH = _DEFAULT_SHELL.length            # ≈ 2.620 m
COM_FROM_TIP = _DEFAULT_SHELL.com_from_tip  # ≈ 0.936 m
I_PARALLEL = _DEFAULT_SHELL.I_parallel    # ≈ 8.24e-5 kg·m²
I_PERP = _DEFAULT_SHELL.I_perp            # ≈ 0.483 kg·m²

# Centre of pressure offset
# CP assumed at geometric centre (L/2 from tip).
# Body z: COM → tip is positive. CP is behind COM → negative z.
CP_OFFSET = COM_FROM_TIP - LENGTH / 2.0   # ≈ -0.374 m (negative in body frame)

# ---------------------------------------------------------------------------
# Release conditions (default: elite male)
# ---------------------------------------------------------------------------
V0 = 30.0                   # Release speed [m/s]
RELEASE_HEIGHT = 2.0        # Release height [m]

# ---------------------------------------------------------------------------
# Optimisation bounds
# ---------------------------------------------------------------------------
THETA_BOUNDS = (15, 50)     # Release angle [degrees]
ALPHA_BOUNDS = (-5, 25)     # Angle of attack [degrees]

# ---------------------------------------------------------------------------
# Angle clipping for aerodynamic coefficients
# ---------------------------------------------------------------------------
# The polynomial fits are only valid for α ∈ [0°, 90°] approximately.
# Beyond this range the cubic terms produce unphysical (negative) coefficients.
ALPHA_CLIP_MIN = 0.0        # Minimum valid AoA for coefficient evaluation [deg]
ALPHA_CLIP_MAX = 90.0       # Maximum valid AoA for coefficient evaluation [deg]

# ---------------------------------------------------------------------------
# Simulation settings
# ---------------------------------------------------------------------------
DT_DEFAULT = 0.001          # Default time step for fixed-step methods [s]
T_MAX_DEFAULT = 10.0        # Maximum simulation time [s]
T_MAX_SAFE = 15.0            # Absolute maximum; simulations exceeding this are invalid

# ---------------------------------------------------------------------------
# Aerodynamic coefficient functions (men's javelin)
# ---------------------------------------------------------------------------
# Polynomial fits from Best et al. (1995), valid for α ∈ [0°, ~90°].
# For α outside this range, coefficients are clamped to the boundary values
# to prevent unphysical results (cubic explosion).


def _clamp_alpha(alpha_deg):
    """Clamp angle of attack to valid range for polynomial coefficients."""
    return float(np.clip(alpha_deg, ALPHA_CLIP_MIN, ALPHA_CLIP_MAX))


def drag_coefficient_men(alpha_deg):
    """
    Drag coefficient C_D for men's javelin.

    Parameters
    ----------
    alpha_deg : float
        Angle of attack [degrees].

    Returns
    -------
    C_D : float
    """
    a = _clamp_alpha(alpha_deg)
    return -2e-6 * a**3 + 0.000242 * a**2 + 0.0077


def lift_coefficient_men(alpha_deg):
    """
    Lift coefficient C_L for men's javelin.

    Parameters
    ----------
    alpha_deg : float
        Angle of attack [degrees].

    Returns
    -------
    C_L : float
    """
    a = _clamp_alpha(alpha_deg) + 5.0
    return -2e-6 * a**3 + 0.000235 * a**2 + 0.001 * a


def drag_coefficient_women(alpha_deg):
    """
    Drag coefficient C_D for women's javelin.
    """
    a = _clamp_alpha(alpha_deg)
    return -1.4e-6 * a**3 + 0.00018 * a**2 + 0.0075


def lift_coefficient_women(alpha_deg):
    """
    Lift coefficient C_L for women's javelin.
    """
    a = _clamp_alpha(alpha_deg) + 5.0
    return -1e-6 * a**3 + 0.00012 * a**2 + 0.0025 * a


def moment_coefficient_men(alpha_deg):
    """
    Pitching moment coefficient C_M about COM for men's javelin.

    C_M = C_L * (CP_offset / L)
    where CP_offset = COM - L/2 (negative in body frame).
    """
    d_cp = COM_FROM_TIP - LENGTH / 2.0  # negative
    C_L = lift_coefficient_men(alpha_deg)
    return C_L * d_cp / LENGTH
