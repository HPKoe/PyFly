"""
Canonical coordinate and quaternion conventions for the javelin model.

The whole package uses one right-handed world frame:

    X = FWD : horizontal throw direction
    Y = UP  : vertical, positive upwards
    Z = LAT : lateral, positive to the thrower's right

This is the convention used by the existing simulation code and by the
legacy datasets.  The manuscript describes the same physical axes with
Z vertical; the mapping is ``X_manuscript = X = FWD``,
``Y_manuscript = Z = LAT`` and ``Z_manuscript = Y = UP``.

All code should index vectors through the symbolic names below rather
than through hard-coded integers.

Quaternions are stored with the scalar **last**, i.e. ``[x, y, z, w]``,
matching :class:`scipy.spatial.transform.Rotation`.  Body angular rates
are expressed in the body frame and the attitude derivative is
``q_dot = 0.5 * q (x) (omega_body, 0)``.
"""

# World-frame axis indices.
FWD = 0
UP = 1
LAT = 2

# Quaternion component indices (scalar last).
QX = 0
QY = 1
QZ = 2
QW = 3

#: Quaternion ordering used throughout the package.
QUATERNION_ORDER = "xyzw"

#: Physical meaning of each world axis, useful for labels and reports.
AXIS_NAMES = {FWD: "FWD", UP: "UP", LAT: "LAT"}
