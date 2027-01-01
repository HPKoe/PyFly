"""The crossflow estimate of pitch damping."""

import numpy as np
import pytest

from pyfly.implements.javelin import params, simulate_release
from pyfly.implements.javelin.aerodynamics import make_pitch_damping

DAMP = make_pitch_damping(params.DEFAULT_SHELL)


def test_no_rotation_no_moment():
    assert DAMP([3.0, -2.0, 29.0], [0.0, 0.0, 0.0], 1.2) == (0.0, 0.0, 0.0)


@pytest.mark.parametrize("omega", [[1.0, 0.0, 0.0], [0.0, -2.0, 0.0], [0.7, 0.4, 5.0]])
def test_moment_opposes_the_rotation(omega):
    m = np.array(DAMP([1.0, 2.0, 30.0], omega, 1.2))
    assert np.dot(m[:2], omega[:2]) < 0 and m[2] == 0.0


def test_rotation_in_still_air_matches_the_integral():
    """Tube turning end over end without forward speed:
    M = -rho/2 Cd d w|w| ∫ |z|³ dz."""
    from pyfly.implements.javelin.hollow_shell import HollowShellSegment, JavelinHollowShell
    tube = JavelinHollowShell([HollowShellSegment(2.0, 0.0125, 0.0125, 0.002, 1550.0, 0.0)])
    m = make_pitch_damping(tube, n_stations=400)([0.0, 0.0, 0.0], [0.0, 1.0, 0.0], 1.0)
    exact = -0.5 * 1.2 * 0.025 * 2 * 1.0**4 / 4
    assert m[1] == pytest.approx(exact, rel=1e-4)


def test_damping_lengthens_the_standard_throw_by_a_few_metres():
    base = simulate_release(30.0, 36.9, -4.8, dt=0.002)
    damped = simulate_release(30.0, 36.9, -4.8, dt=0.002, pitch_damping=True)
    assert 1.0 < damped["tip_distance"] - base["tip_distance"] < 5.0


def test_damping_changes_the_polynomial_throw_by_less_than_a_metre():
    base = simulate_release(30.0, 43.1, 0.5, dt=0.002, model="gonzalez2019")
    damped = simulate_release(30.0, 43.1, 0.5, dt=0.002, model="gonzalez2019",
                              pitch_damping=True)
    assert 0.0 < abs(damped["tip_distance"] - base["tip_distance"]) < 1.0
