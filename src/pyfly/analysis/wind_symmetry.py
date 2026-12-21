"""Wind-direction analysis helpers.

Canonical wind azimuth convention (matching ``scripts/wind_sweep.py`` and
``tests/unit/test_symmetry.py``):

    phi = 0 deg   -> headwind    [-speed, 0, 0]
    phi = 90 deg  -> crosswind   [0, 0, +speed]
    phi = 180 deg -> tailwind    [+speed, 0, 0]
    phi = 270 deg -> crosswind   [0, 0, -speed]

Mirror symmetry: the physical mirror plane of a planar throw is the vertical
plane containing the throwing direction, i.e. the reflection z -> -z.  Under
that reflection the wind azimuth maps phi -> -phi (mod 360), so a correct
model must satisfy::

    R(phi) = R(360 - phi)
    z(phi) = -z(360 - phi)

Verified numerically with the corrected model: R(30) = R(330) to 0.0000 m,
whereas R(30) != R(150) (headwind vs tailwind are *not* mirror images).
"""

import numpy as np
import pandas as pd


def wind_velocity_from_direction(phi_deg: float, speed: float) -> np.ndarray:
    """Return the world-frame wind velocity vector for azimuth ``phi_deg``."""
    r = np.radians(phi_deg)
    return np.array([-speed * np.cos(r), 0.0, speed * np.sin(r)])


def mirror_phi(phi_deg: float) -> float:
    """Mirror azimuth under the lateral reflection z -> -z: phi -> (360 - phi) % 360."""
    return (360.0 - phi_deg) % 360.0


def check_mirror_symmetry(
    df: pd.DataFrame,
    phi_col: str = "phi_deg",
    range_col: str = "range_opt",
    z_col: str = "lateral_drift_z_m",
    tol: float = 1e-6,
    z_tol: float = None,
) -> list:
    """Check R(phi) = R(mirror) and z(phi) = -z(mirror) for every paired row.

    Returns a list of human-readable failure strings; an empty list means the
    symmetry holds within ``tol`` for range and ``z_tol`` for drift (default:
    ``tol``).  Unpaired azimuths are skipped.  The default suits flights with
    identical release; for separately optimised releases use about 1e-3 m for
    the range and 0.05 m for the drift, which follows the small differences
    in the optimal angles.
    """
    if z_tol is None:
        z_tol = tol
    failures = []
    indexed = {float(row[phi_col]): row for _, row in df.iterrows()}
    for phi, row in indexed.items():
        partner = mirror_phi(phi)
        if partner not in indexed:
            continue
        if partner == phi:      # 0 and 180 deg: no sideways force, so no drift
            z = float(row[z_col])
            if not abs(z) <= z_tol:
                failures.append(f"phi={phi:g}: drift z={z:+.3e} m (tol {z_tol:g})")
            continue
        if phi > partner:
            continue  # report each mirror pair once
        other = indexed[partner]
        d_r = float(row[range_col]) - float(other[range_col])
        d_z = float(row[z_col]) + float(other[z_col])
        if not (abs(d_r) <= tol and abs(d_z) <= z_tol):     # also catches NaN
            failures.append(
                f"phi={phi:g} vs mirror={partner:g}: dR={d_r:+.3e} m, "
                f"z(phi)+z(mirror)={d_z:+.3e} m (tol {tol:g} / {z_tol:g})"
            )
    return failures
