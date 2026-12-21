"""Tests for the values reported by ``simulate_release``."""

import numpy as np
import pytest
from scipy.spatial.transform import Rotation as R

from javelin.dynamics.flight import simulate_release
from javelin.physics.conventions import UP


def _body_axis(state):
    return R.from_quat(state[6:10]).as_matrix()[:, 2]


@pytest.mark.parametrize("theta,alpha", [(36.0, 5.0), (45.0, 0.0), (15.0, 0.0)])
def test_impact_attitude_is_body_axis_elevation(theta, alpha):
    res = simulate_release(30.0, theta, alpha, dt=0.002)
    expected = np.degrees(np.arcsin(_body_axis(res["impact_state"])[UP]))
    assert res["impact_attitude_deg"] == pytest.approx(expected, abs=1e-9)
    assert res["tip_first"] and res["impact_attitude_deg"] < 0.0
