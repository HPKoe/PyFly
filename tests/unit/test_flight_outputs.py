"""Tests for the values reported by ``simulate_release``."""

import numpy as np
import pytest
from scipy.spatial.transform import Rotation as R

from javelin.dynamics.flight import simulate_release
from javelin.geometry.hollow_shell import JavelinHollowShell
from javelin.geometry.segments import (
    mens_competition_javelin, womens_competition_javelin,
)
from javelin.physics.conventions import UP


def _body_axis(state):
    return R.from_quat(state[6:10]).as_matrix()[:, 2]


@pytest.mark.parametrize("theta,alpha", [(36.0, 5.0), (45.0, 0.0), (15.0, 0.0)])
def test_impact_attitude_is_body_axis_elevation(theta, alpha):
    res = simulate_release(30.0, theta, alpha, dt=0.002)
    expected = np.degrees(np.arcsin(_body_axis(res["impact_state"])[UP]))
    assert res["impact_attitude_deg"] == pytest.approx(expected, abs=1e-9)
    assert res["tip_first"] and res["impact_attitude_deg"] < 0.0


@pytest.mark.parametrize("segments", [mens_competition_javelin,
                                      womens_competition_javelin])
def test_tip_distance_uses_the_simulated_javelin(segments):
    shell = JavelinHollowShell(segments())
    res = simulate_release(30.0, 36.0, 5.0, shell=shell, dt=0.002)
    state = res["impact_state"]
    tip = state[:3] + shell.com_from_tip * _body_axis(state)
    # Tip-first landing: the real tip touches the ground at impact.
    assert abs(tip[UP]) < 1e-4
    assert res["tip_distance"] == pytest.approx(np.hypot(tip[0], tip[2]), abs=1e-9)
