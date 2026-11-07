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
) -> list:
    """Check R(phi) = R(mirror) and z(phi) = -z(mirror) for every paired row.

    Returns a list of human-readable failure strings; an empty list means the
    symmetry holds within ``tol``.  Unpaired azimuths are skipped.
    """
    failures = []
    indexed = {float(row[phi_col]): row for _, row in df.iterrows()}
    for phi, row in indexed.items():
        partner = mirror_phi(phi)
        if partner == phi or partner not in indexed:
            continue
        if phi > partner:
            continue  # report each mirror pair once
        other = indexed[partner]
        d_r = float(row[range_col]) - float(other[range_col])
        d_z = float(row[z_col]) + float(other[z_col])
        if abs(d_r) > tol or abs(d_z) > tol:
            failures.append(
                f"phi={phi:g} vs mirror={partner:g}: dR={d_r:+.3e} m, "
                f"z(phi)+z(mirror)={d_z:+.3e} m (tol {tol:g})"
            )
    return failures
