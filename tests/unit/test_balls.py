"""Shot put and hammer."""

import numpy as np
import pytest

from pyfly.core.environment import Environment
from pyfly.implements.ball import hammer, shot_put, simulate_ball


def _vacuum_range(v, angle, h, g=9.81):
    a = np.radians(angle)
    return v * np.cos(a) * (v * np.sin(a) + np.sqrt((v * np.sin(a))**2 + 2 * g * h)) / g


@pytest.mark.parametrize("make", [shot_put, hammer])
def test_without_air_the_range_is_the_parabola(make):
    vacuum = Environment(air_density=0.0, gravity=9.81)
    res = simulate_ball(make(), 14.0, 38.0, 2.2, vacuum, dt=0.001)
    radius = make().aero.length / 2
    # the flight ends when the surface touches the ground
    assert res["distance"] == pytest.approx(_vacuum_range(14.0, 38.0, 2.2 - radius), abs=1e-6)


def test_air_costs_the_shot_only_a_few_centimetres():
    still = simulate_ball(shot_put(), 14.0, 38.0, 2.2, dt=0.001)["distance"]
    vacuum = simulate_ball(shot_put(), 14.0, 38.0, 2.2,
                           Environment(air_density=0.0), dt=0.001)["distance"]
    assert 0.02 < vacuum - still < 0.3


def test_hammer_loses_more_than_the_shot():
    """Same speed and angle: wire and handle add drag."""
    args = (28.0, 42.0, 1.5)
    shot = simulate_ball(shot_put(), *args)["distance"]
    ham = simulate_ball(hammer(), *args)["distance"]
    assert ham < shot
