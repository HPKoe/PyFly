"""Javelin models from the literature against published throws."""

from dataclasses import replace

import numpy as np
import pytest

from pyfly.core.environment import Environment
from pyfly.core.flight import body_axis, fly
from pyfly.implements.javelin.flight import javelin, release_state

# Hubbard & Alaways (1987): their javelin and three simulated throws
# (speed, release angle, angle of attack, pitch rate [deg/s], distance).
_MASS, _INERTIA, _TIP, _LENGTH = 0.8, 0.41, 1.04, 2.6
THROWS = [(25.61, 30.19, -0.45, 0.74, 69.9),
          (25.61, 28.39, -9.37, 13.26, 67.7),
          (31.1, 30.84, -1.83, 3.1, 103.9)]


def _hubbard_javelin(model):
    def measure(state):
        tip = state[:3] + _TIP * body_axis(state)
        return float(np.hypot(tip[0], tip[2]))

    return replace(javelin(model=model), mass=_MASS, inertia_transverse=_INERTIA,
                   lowest_point=lambda u: min(_TIP * u, -(_LENGTH - _TIP) * u),
                   measure=measure)


@pytest.mark.parametrize("v,theta,alpha,rate,distance", THROWS)
def test_hubbard_throws(v, theta, alpha, rate, distance):
    res = fly(_hubbard_javelin("hubbard1987"),
              release_state(v, theta, alpha, 2.0, omega_pitch=np.radians(rate)),
              Environment(air_density=1.2, gravity=9.81), dt=0.002)
    assert res["valid"]
    assert res["distance"] == pytest.approx(distance, rel=0.01)


def test_default_model_falls_short_of_the_published_throws():
    """Documents the problem of 1.11: about 12 % shorter."""
    v, theta, alpha, rate, distance = THROWS[0]
    res = fly(_hubbard_javelin("gonzalez2019"),
              release_state(v, theta, alpha, 2.0, omega_pitch=np.radians(rate)),
              Environment(air_density=1.2, gravity=9.81), dt=0.002)
    assert res["distance"] < 0.9 * distance


def test_seo_moment_is_nose_up_at_small_angles():
    aero = javelin(model="seo2023_women").aero
    assert aero.moment(6.0) > 0 > aero.moment(16.0)
