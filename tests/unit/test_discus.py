"""Discus against the values published by Hubbard & Cheng (2007)."""

import numpy as np
import pytest

from pyfly.core.environment import Environment
from pyfly.implements.discus import (
    MEN, best_release, discus, release_state, simulate_throw,
)
from pyfly.implements.discus.models import build_model, list_models

# Their reference throw: 25 m/s, 42 rad/s, 1.8 m, 38.4 / 30.7 / 54.4 deg.
REFERENCE = dict(speed=25.0, flight_angle_deg=38.4, pitch_deg=30.7, roll_deg=54.4)


def test_reference_throw():
    """Published: 69.39 m, 3.77 s, 6.88 m to the right.

    The coefficients are digitised from their Fig. 2, so the tolerance is 0.5 %.
    """
    res = simulate_throw(**REFERENCE)
    assert res["valid"]
    assert res["distance"] == pytest.approx(69.39, rel=0.005)
    assert res["impact_time"] == pytest.approx(3.77, rel=0.005)
    assert res["impact_state"][2] == pytest.approx(6.88, rel=0.01)


def test_best_womens_release():
    """Published: 72.13 m at 25 m/s and 60 rad/s."""
    best = best_release(sex="women", n_starts=4, dt=0.01)
    assert best.value == pytest.approx(72.13, rel=0.01)


def test_seo_womens_discus():
    """Seo et al. (2015): 76.6 m at 26 m/s with their own coefficients."""
    from dataclasses import replace
    from pyfly.implements.discus import WOMEN
    props = replace(WOMEN, inertia_axial=0.0058,
                    inertia_transverse=1.92 * 0.0058 - 0.00813,
                    typical_spin=7 * 2 * np.pi)
    best = best_release(26.0, sex="women", implement=discus("women", "seo2015", props),
                        n_starts=4, dt=0.01)
    assert best.value == pytest.approx(76.6, rel=0.01)


def test_vacuum_optimum():
    """Published: 65.49 m at 25 m/s without air."""
    vacuum = Environment(air_density=0.0, gravity=9.81)
    best = best_release(env=vacuum, n_starts=2, dt=0.02)
    assert best.value == pytest.approx(65.49, abs=0.02)
    assert best.x[0] == pytest.approx(44.2, abs=0.3)


def test_left_hand_is_the_mirror_image():
    right = simulate_throw(**REFERENCE)
    left = simulate_throw(**REFERENCE, hand="left")
    # the mirrored body axes are stepped differently: rounding of the time step
    assert left["distance"] == pytest.approx(right["distance"], abs=1e-4)
    assert left["impact_state"][2] == pytest.approx(-right["impact_state"][2], abs=1e-4)


def test_spin_of_a_right_handed_throw_is_clockwise_from_above():
    state = release_state(**REFERENCE)
    axis_up = 1 - 2 * (state[6]**2 + state[7]**2)
    assert state[12] * axis_up < 0


def test_release_without_wobble_has_no_nutation():
    """Without the matching transverse rate the axis nods at about
    (I_axial / I_transverse) x spin; with it the motion is smooth."""
    from pyfly.core.flight import fly
    body, env = discus(), Environment(air_density=1.23, gravity=9.81)
    smooth = release_state(**REFERENCE, implement=body, env=env)
    nodding = smooth.copy()
    nodding[10:12] = 0.0

    def roughness(state):
        w = fly(body, state, env, dt=0.001, t_max=0.3)["y"][:, 10:12]
        size = np.linalg.norm(w, axis=1)    # body components turn with the spin
        return np.abs(np.diff(size, 2)).max()

    assert roughness(smooth) < 0.1 * roughness(nodding)


def test_rim_touches_the_ground_first():
    body = discus()
    assert body.lowest_point(1.0) == pytest.approx(-MEN.rim_thickness / 2)
    assert body.lowest_point(0.0) == pytest.approx(-MEN.diameter / 2)


def test_rules_measure_from_the_circle_and_check_the_sector():
    body = discus(measure="circle", release_offset=0.8)
    state = np.zeros(13)
    state[0] = 60.0
    assert body.measure(state) == pytest.approx(60.8 - 1.25)
    state[2] = 30.0
    assert body.check_landing(state) == ["landed outside the sector"]


@pytest.mark.parametrize("name", list_models())
def test_models_are_odd_in_lift_and_moment_and_stall(name):
    aero = build_model(name, 0.221)
    assert aero.lift(0.0) == pytest.approx(0.0, abs=0.02)
    peak = max(range(0, 60), key=aero.lift)
    assert 20 <= peak <= 40, "stall angle"
    assert aero.lift(peak + 6) < 0.9 * aero.lift(peak), "lift drops after the stall"
    assert aero.drag(90.0) > aero.drag(0.0)


def test_mirrored_wind_needs_the_other_hand():
    """A spinning discus is not mirror-symmetric on its own: a wind from the
    left on a right-handed throw equals a wind from the right on a
    left-handed one, but not on a right-handed one."""
    from dataclasses import replace as _replace
    from pyfly.core.wind import wind_velocity_from_direction
    from pyfly.implements.discus.studies import AIR

    def thrown(phi, hand):
        env = _replace(AIR, wind=tuple(wind_velocity_from_direction(phi, 5.0)))
        return simulate_throw(**REFERENCE, hand=hand, env=env)

    right, left = thrown(30.0, "right"), thrown(330.0, "left")
    assert left["distance"] == pytest.approx(right["distance"], abs=1e-4)
    assert left["impact_state"][2] == pytest.approx(-right["impact_state"][2], abs=1e-4)
    assert abs(thrown(330.0, "right")["distance"] - right["distance"]) > 0.5


def test_robustness_of_a_fixed_throw():
    from pyfly.analysis.robustness import release_spread
    spread = release_spread(lambda x: 70.0 - (x[0] - 1.0) ** 2, [1.0], [0.1], n=400)
    assert spread["nominal"] == 70.0 and spread["mean"] < 70.0
    assert spread["invalid"] == 0.0 and 0.0 < spread["std"] < 0.05
