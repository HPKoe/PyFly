"""
Coordinate transforms for the javelin simulation.

Extracted from Doc/archive/OldStructure/FlyModels/javelineRigid.py.
Provides body-to-world rotation matrix construction and related utilities.
"""

import numpy as np
from scipy.spatial.transform import Rotation


def orthonormal_basis_from_z(z_axis, reference=np.array([0., 0., 1.])):
    """
    Construct an orthonormal basis (3×3 rotation matrix) given the z-axis.

    The x-axis is chosen perpendicular to both z_axis and a reference vector,
    falling back to another reference if necessary. The y-axis completes the
    right-handed system.

    Parameters
    ----------
    z_axis : array_like, shape (3,)
        Unit vector defining the third column of the rotation matrix
        (body z-axis in world coordinates).
    reference : array_like, shape (3,), optional
        A vector used to define the x-axis direction. If the reference is
        parallel to z_axis, a default reference (1,0,0) is used.

    Returns
    -------
    R : np.ndarray, shape (3,3)
        Rotation matrix from body to world: v_world = R @ v_body.
        The body axes are [x_body, y_body, z_body] = R[:,0], R[:,1], R[:,2].
    """
    z = np.asarray(z_axis, dtype=float).flatten()
    z = z / np.linalg.norm(z)

    ref = np.asarray(reference, dtype=float).flatten()
    ref = ref / np.linalg.norm(ref)

    x = np.cross(ref, z)
    if np.linalg.norm(x) < 1e-12:
        x = np.cross(np.array([1., 0., 0.]), z)
        if np.linalg.norm(x) < 1e-12:
            x = np.cross(np.array([0., 1., 0.]), z)
    x = x / np.linalg.norm(x)

    y = np.cross(z, x)
    y = y / np.linalg.norm(y)

    R = np.column_stack((x, y, z))
    return R


def rotation_matrix_from_euler(roll, pitch, yaw):
    """
    Build a rotation matrix from Euler angles (ZYX convention).

    Applies yaw (about Z), then pitch (about Y), then roll (about X).
    The resulting matrix transforms from body to world frame.

    Parameters
    ----------
    roll : float
        Roll angle [rad] — rotation about the body x-axis.
    pitch : float
        Pitch angle [rad] — rotation about the body y-axis.
    yaw : float
        Yaw angle [rad] — rotation about the body z-axis.

    Returns
    -------
    R : np.ndarray, shape (3,3)
        Rotation matrix body→world.
    """
    cr, sr = np.cos(roll), np.sin(roll)
    cp, sp = np.cos(pitch), np.sin(pitch)
    cy, sy = np.cos(yaw), np.sin(yaw)

    R_x = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    R_y = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]])
    R_z = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])

    return R_z @ R_y @ R_x


def quaternion_to_rotation_matrix(q):
    """
    Convert a quaternion to a 3×3 rotation matrix.

    Parameters
    ----------
    q : array_like, shape (4,)
        Quaternion [x, y, z, w] (scalar-last); normalised internally.

    Returns
    -------
    R : np.ndarray, shape (3,3)
        Rotation matrix body→world.
    """
    return Rotation.from_quat(np.asarray(q, dtype=float)).as_matrix()


def rotation_matrix_to_quaternion(R):
    """
    Convert a 3×3 rotation matrix to a quaternion.

    Parameters
    ----------
    R : np.ndarray, shape (3,3)
        Rotation matrix.

    Returns
    -------
    q : np.ndarray, shape (4,)
        Unit quaternion [x, y, z, w] (scalar-last) with w >= 0.
    """
    return Rotation.from_matrix(np.asarray(R, dtype=float)).as_quat(canonical=True)
