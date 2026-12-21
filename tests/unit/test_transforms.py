"""Tests for the quaternion helpers (scalar-last, like the whole project)."""

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from javelin.physics.transforms import (
    quaternion_to_rotation_matrix, rotation_matrix_to_quaternion,
)


def test_identity_is_scalar_last():
    assert np.allclose(quaternion_to_rotation_matrix([0, 0, 0, 1]), np.eye(3))
    assert np.allclose(rotation_matrix_to_quaternion(np.eye(3)), [0, 0, 0, 1])


@pytest.mark.parametrize("rotvec", [
    [np.pi, 0, 0], [0, np.pi, 0], [0, 0, np.pi],   # 180 deg: used to divide by zero
    [0.3, -1.2, 0.7],
])
def test_roundtrip(rotvec):
    matrix = Rotation.from_rotvec(rotvec).as_matrix()
    q = rotation_matrix_to_quaternion(matrix)
    assert np.linalg.norm(q) == pytest.approx(1.0)
    assert np.allclose(quaternion_to_rotation_matrix(q), matrix)
