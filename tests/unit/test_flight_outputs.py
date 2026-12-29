"""Tests for the values reported by ``simulate_release``."""

import numpy as np
import pytest
from scipy.spatial.transform import Rotation as R

from pyfly.implements.javelin.flight import (
    alpha_history_deg, simulate_release, validate_flight,
)
from pyfly.implements.javelin.hollow_shell import JavelinHollowShell
from pyfly.implements.javelin.segments import (
    mens_competition_javelin, womens_competition_javelin,
)
from pyfly.core.conventions import UP


def _body_axis(state):
    return R.from_quat(state[6:10]).as_matrix()[:, 2]


@pytest.mark.parametrize("theta,alpha", [(36.0, 5.0), (45.0, 0.0), (30.0, -5.0)])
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


@pytest.mark.parametrize("wind", [(-10.0, 0.0, 0.0), (0.0, 0.0, 5.0)])
def test_alpha_max_is_measured_against_the_air(wind):
    res = simulate_release(30.0, 35.0, 0.0, wind_velocity=wind, dt=0.002)
    alphas = []
    for state in res["y"]:
        v_air = state[3:6] - np.array(wind)
        cos_a = _body_axis(state) @ v_air / np.linalg.norm(v_air)
        alphas.append(np.degrees(np.arccos(np.clip(cos_a, -1.0, 1.0))))
    assert res["alpha_max_deg"] == pytest.approx(max(alphas), abs=1e-9)
    ground = alpha_history_deg(res["y"]).max()
    assert abs(res["alpha_max_deg"] - ground) > 1.0


def test_unknown_ground_reference_is_rejected():
    with pytest.raises(ValueError, match="ground_reference"):
        simulate_release(30.0, 36.0, 0.0, ground_reference="tipp")


def test_com_reference_reports_no_tip_distance():
    res = simulate_release(30.0, 36.0, 0.0, ground_reference="com", dt=0.002)
    assert res["range_com_x"] > 0.0
    assert res["tip_distance"] is None


def test_free_flight_is_not_a_valid_throw():
    res = simulate_release(30.0, 36.0, 0.0, ground_reference="none",
                           dt=0.01, t_max=1.0)
    assert res["impact_state"] is None and res["impact_time"] is None
    assert res["out_of_validity"]


@pytest.mark.parametrize("key,reason", [("alpha_max_deg", "alpha_max"),
                                        ("tip_first", "no landing")])
def test_validate_flight_requires_all_documented_values(key, reason):
    res = simulate_release(30.0, 36.0, 0.0, dt=0.01)
    assert validate_flight(res) == (True, [])
    ok, reasons = validate_flight({**res, key: None})
    assert not ok and reason in reasons[0]


def test_pitch_rate_turns_the_nose_up_without_spin():
    res = simulate_release(30.0, 35.0, 0.0, omega_pitch=0.5, dt=1e-3)
    elevation = np.degrees(np.arcsin([_body_axis(s)[UP] for s in res["y"][:11]]))
    rate = (elevation[10] - elevation[0]) / (res["t"][10] - res["t"][0])
    assert rate == pytest.approx(np.degrees(0.5), rel=0.02)
    assert abs(res["y"][0, 12]) < 1e-12      # no spin about the long axis
    assert np.abs(res["y"][:, 2]).max() < 1e-9  # the flight stays planar


def test_pitch_rate_and_spin_are_different_inputs():
    base = simulate_release(30.0, 35.0, 0.0, dt=0.002)["tip_distance"]
    spin = simulate_release(30.0, 35.0, 0.0, omega_axial=0.5, dt=0.002)["tip_distance"]
    pitch = simulate_release(30.0, 35.0, 0.0, omega_pitch=0.5, dt=0.002)["tip_distance"]
    assert spin == pytest.approx(base, abs=1e-3)
    assert abs(pitch - base) > 0.05


def test_pitch_rate_adds_no_spin_to_a_yawed_javelin():
    axis = np.array([np.cos(0.6) * np.cos(0.3), np.sin(0.6), np.cos(0.6) * np.sin(0.3)])
    res = simulate_release(30.0, 35.0, 0.0, orientation=axis, omega_pitch=1.0, dt=0.01)
    assert abs(res["y"][0, 12]) < 1e-12
    assert np.linalg.norm(res["y"][0, 10:12]) == pytest.approx(1.0)
    assert _body_axis(res["y"][1])[UP] > axis[UP]


def test_flight_beyond_90_degrees_is_invalid_and_rejected():
    from pyfly.core import wind_velocity_from_direction
    from pyfly.implements.javelin.range_optimizer import _compute_range_single
    wind = wind_velocity_from_direction(180.0, 10.0)
    res = simulate_release(20.0, 40.0, 15.0, wind_velocity=wind, dt=0.005)
    assert res["alpha_max_deg"] > 90.0 and res["out_of_validity"]
    assert any("exceeds" in r for r in res["out_of_validity_reasons"])
    from pyfly.implements.javelin import params
    assert _compute_range_single(20.0, 40.0, 15.0, 0.0, 0.0, params.DEFAULT_SHELL,
                                 params.GRAVITY, wind_velocity=wind, dt=0.005) == -1.0


def test_spin_changes_the_crosswind_drift():
    from pyfly.core import wind_velocity_from_direction
    wind = wind_velocity_from_direction(90.0, 5.0)

    def drift(spin):
        res = simulate_release(30.0, 36.0, 5.0, wind_velocity=wind,
                               omega_axial=spin, dt=0.002)
        return res["impact_state"][2]

    still, plus, minus = drift(0.0), drift(20.0), drift(-20.0)
    assert abs(plus - still) > 0.005
    assert (plus - still) * (minus - still) < 0


def test_flight_beyond_the_end_of_the_data_is_invalid():
    """The data end at 30 deg (standard model) or 44.8 deg (hubbard1987);
    a fast pitch-up passes them."""
    std = simulate_release(30.0, 42.4, -5.3, omega_pitch=1.0, dt=0.002)
    assert std["alpha_limit_deg"] == 30.0
    assert 30.0 < std["alpha_max_deg"] < 90.0 and std["out_of_validity"]
    res = simulate_release(30.0, 36.9, -4.8, omega_pitch=1.5, dt=0.002, model="hubbard1987")
    assert res["alpha_limit_deg"] == 44.8
    assert 44.8 < res["alpha_max_deg"] < 90.0 and res["out_of_validity"]
    poly = simulate_release(30.0, 36.9, -4.8, omega_pitch=1.5, dt=0.002, model="gonzalez2019")
    assert poly["alpha_limit_deg"] == 90.0
