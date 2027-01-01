"""
Parameters of the javelin.

Single source of truth for its aerodynamic constants, release conditions and
simulation settings; gravity and air density come from core.environment. Every script, figure, and manuscript table
should import from here rather than hardcoding values.

Conventions
-----------
- World frame (see :mod:`pyfly.core.conventions`):
  X = FWD (horizontal throw direction), Y = UP (vertical), Z = LAT (lateral).
- Body frame: z = longitudinal axis (COM → front tip), x, y = lateral.
- Quaternions are scalar-last ``[x, y, z, w]`` (scipy order).
- Wind direction φ: v_wind = V·(−cos φ, 0, sin φ).  0° = headwind, 90° = crosswind
  from the left (blowing towards +Z, the thrower's right), 180° = tailwind,
  270° = crosswind from the right.  See analysis.wind_symmetry.
- Angle of attack α: angle between javelin axis (ẑ_b) and relative air velocity.
- Release angle θ: elevation of COM velocity vector above horizontal.
- Attitude angle ϑ: elevation of javelin axis above horizontal.
- d_CP = x_CP - x_COM, positive when CP is aft (behind) COM.
  In body frame this is a negative z coordinate.

References
----------
- World Athletics (2024) Competition Rules, C3.1–C3.4.
- González-Martínez, Martínez-Rodríguez & Laffita-Leyva (2019), RICYDE 15(56),
  137-153: CFD coefficients, cubic fits eqs. 6-9 (the legacy code attributed
  them to Best et al. 1995, which gives other fits).
"""

import numpy as np
from pyfly.core.aerodynamics import LIFT_DIRECTION_EPS
from pyfly.core.environment import GRAVITY, RHO_AIR
from pyfly.implements.javelin.segments import mens_competition_javelin
from pyfly.implements.javelin.hollow_shell import JavelinHollowShell

# ---------------------------------------------------------------------------
# Physical constants
# ---------------------------------------------------------------------------
REFERENCE_AREA = 0.04725   # Reference cross-sectional area [m²]
# NOTE: This value (0.04725 m²) comes from the legacy code
# (Doc/archive/OldStructure/ProcessCSV/processCVSJ.py line 251):
#     Sk = 0.04725  # stimate 25 mm max diameter * 2.7 /2
# The arithmetic in that comment does not give the value: 0.025 m × 2.7 m / 2
# = 0.03375 m²; 0.04725 m² = 1.4 × that, or 0.035 m × 2.7 m / 2.  The origin
# is unknown (TODO.md, open questions).  The planform area of the shell model
# is 0.0607 m².
# It is used as an estimated planform area for the men's javelin.
# The equivalent circular cross-section area πR² with R = 12.5 mm is
# 4.91×10⁻⁴ m² (the value declared in manuscripts v3/v4 Table 2).
# The factor of ~96 between the two is consistent with the ratio between
# planform and frontal area for a slender body of this aspect ratio.
# The polynomial coefficients of González-Martínez et al. (2019) are fits
# that already absorb this choice; therefore both the coefficients and
# REFERENCE_AREA must be kept as a self-consistent pair.  Changing to
# πR² would require rescaling the coefficients, which is not justified
# without the original wind-tunnel data.

# ---------------------------------------------------------------------------
# Javelin geometry (from hollow shell model); DEFAULT_SHELL is the men's
# competition javelin used wherever no other shell is given.
# ---------------------------------------------------------------------------
DEFAULT_SHELL = JavelinHollowShell(mens_competition_javelin())

MASS = DEFAULT_SHELL.mass                # ≈ 0.801 kg
LENGTH = DEFAULT_SHELL.length            # ≈ 2.620 m
COM_FROM_TIP = DEFAULT_SHELL.com_from_tip  # ≈ 0.936 m
I_PARALLEL = DEFAULT_SHELL.I_parallel    # ≈ 8.24e-5 kg·m²
I_PERP = DEFAULT_SHELL.I_perp            # ≈ 0.483 kg·m²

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
ALPHA_BOUNDS = (-15, 25)    # Signed pitch angle of attack [degrees]
# The lower bound allows the negative α observed in optimisations
# (the v4 "optimum" at −7.1° is outside the previous −5° bound).
# The upper bound is well within the C_D/C_L polynomial validity (±90°).

# Grid step for optimisation grid search
GRID_THETA_STEP = 1.0       # Step for θ₀ grid [degrees]
GRID_ALPHA_STEP = 1.0       # Step for α₀ grid [degrees]

# ---------------------------------------------------------------------------
# Aerodynamic validity domain
# ---------------------------------------------------------------------------
# The polynomial fits are only supported for α ∈ [0°, 90°].  Outside this
# range the coefficients are still evaluated (they are never silently
# clipped) but the simulation flags the result as out of validity.
ALPHA_VALIDITY_MIN = 0.0     # Minimum supported AoA [deg]
ALPHA_VALIDITY_MAX = 90.0    # Maximum supported AoA [deg]

# Tolerance for lateral drift in a perfectly planar flight test [m].
PLANAR_DRIFT_TOL = 1e-9

# ---------------------------------------------------------------------------
# Simulation settings
# ---------------------------------------------------------------------------
DT_DEFAULT = 0.001          # Default time step for fixed-step methods [s]
T_MAX_DEFAULT = 10.0        # Maximum simulation time [s]
T_MAX_SAFE = 15.0            # Absolute maximum; simulations exceeding this are invalid

# ---------------------------------------------------------------------------
# Aerodynamic coefficient functions
# ---------------------------------------------------------------------------
# Polynomial fits of González-Martínez et al. (2019, CFD), supported for α ∈ [0°, 90°].
# The polynomials are NOT clipped here; only the lift near alpha = 0 is blended
# to zero (see LIFT_BLEND_DEG).
# Callers must record when α leaves the supported domain (see flight.py).


def alpha_within_validity(alpha_deg):
    """Return True when ``alpha_deg`` lies inside the supported table domain."""
    return ALPHA_VALIDITY_MIN <= float(alpha_deg) <= ALPHA_VALIDITY_MAX


# The lift fits are evaluated at alpha + 5 deg and do not vanish at alpha = 0,
# although a symmetric body aligned with the airflow has no lift.  Because the
# lift direction flips there, the force would jump.  Below this angle the fit
# is therefore blended smoothly to zero; above it the fit is unchanged.
# Modelling choice: 2 deg changes the range by less than 0.1 m.
LIFT_BLEND_DEG = 2.0


def _lift_blend(alpha_deg):
    """Factor rising smoothly from 0 at alpha = 0 to 1 at LIFT_BLEND_DEG."""
    a = abs(float(alpha_deg))
    return np.sin(0.5 * np.pi * a / LIFT_BLEND_DEG) if a < LIFT_BLEND_DEG else 1.0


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
    a = float(alpha_deg)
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
    a = float(alpha_deg) + 5.0
    return _lift_blend(alpha_deg) * (-2e-6 * a**3 + 0.000235 * a**2 + 0.001 * a)


def drag_coefficient_women(alpha_deg):
    """
    Drag coefficient C_D for women's javelin.
    """
    a = float(alpha_deg)
    return -1.4e-6 * a**3 + 0.00018 * a**2 + 0.0075


def lift_coefficient_women(alpha_deg):
    """
    Lift coefficient C_L for women's javelin.
    """
    a = float(alpha_deg) + 5.0
    return _lift_blend(alpha_deg) * (-1e-6 * a**3 + 0.00012 * a**2 + 0.0025 * a)


def moment_coefficient_men(alpha_deg):
    """
    Pitching moment coefficient C_M about COM for men's javelin.

    Lift and drag both act at the CP; only their part across the body axis,
    C_N = C_L cos(alpha) + C_D sin(alpha), has a lever arm::

        C_M = C_N * CP_OFFSET / L

    CP_OFFSET is negative (CP aft of the COM), so C_M < 0 (nose-down,
    restoring) for alpha > 0.
    """
    a = np.radians(float(alpha_deg))
    c_n = (lift_coefficient_men(alpha_deg) * np.cos(a)
           + drag_coefficient_men(alpha_deg) * np.sin(a))
    return c_n * CP_OFFSET / LENGTH
