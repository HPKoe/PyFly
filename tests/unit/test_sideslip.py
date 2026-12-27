"""Yaw (sideslip) angle at release."""

import numpy as np
import pytest

from pyfly.core.flight import body_axis
from pyfly.implements.javelin.flight import release_state, simulate_release
from pyfly.implements.javelin.studies import sideslip


def test_sideslip_turns_the_javelin_about_the_vertical():
    state = release_state(30.0, 36.0, -4.0, sideslip_deg=5.0)
    axis = body_axis(state)
    attitude, beta = np.radians([32.0, 5.0])
    assert axis == pytest.approx([np.cos(attitude) * np.cos(beta), np.sin(attitude),
                                  np.cos(attitude) * np.sin(beta)], abs=1e-12)
    assert np.array_equal(state[3:6], release_state(30.0, 36.0, -4.0)[3:6])
    assert np.array_equal(release_state(30.0, 36.0, -4.0, sideslip_deg=0.0),
                          release_state(30.0, 36.0, -4.0))


def test_sideslip_and_orientation_exclude_each_other():
    with pytest.raises(ValueError, match="orientation"):
        release_state(30.0, 36.0, 0.0, orientation=[1.0, 0.0, 0.0], sideslip_deg=2.0)


@pytest.mark.parametrize("model", sideslip.MODELS)
def test_sideslip_without_spin_is_mirror_symmetric_and_costs_range(model):
    rows = [sideslip.throw(model, 0.0, b, 37.0, -5.0) for b in (-6.0, 0.0, 6.0)]
    left, straight, right = rows
    assert left["valid"] and straight["valid"] and right["valid"]
    assert left["tip_distance_m"] == pytest.approx(right["tip_distance_m"], abs=1e-6)
    assert left["lateral_m"] == pytest.approx(-right["lateral_m"], abs=1e-6)
    assert straight["lateral_m"] == pytest.approx(0.0, abs=1e-9)
    assert right["tip_distance_m"] < straight["tip_distance_m"]
    assert right["release_incidence_deg"] > straight["release_incidence_deg"] == pytest.approx(5.0)


def test_nose_to_the_right_drifts_to_the_right_with_hubbard():
    res = simulate_release(30.0, 37.0, -5.0, sideslip_deg=6.0, model="hubbard1987", dt=0.002)
    assert res["impact_state"][2] > 0.1        # 0.15 m with the TR38 shell


def test_loss_is_measured_against_a_straight_release():
    df = sideslip.run(models=("hubbard1987",), sideslips=(0.0, 4.0), spins=(0.0,),
                      modes=("fixed",))
    assert list(df["loss_m"].round(9)) == [0.0, pytest.approx(df["loss_m"].iloc[1])]
    assert df["loss_m"].iloc[1] > 0.0


def test_flow_direction_of_a_crosswind():
    from pyfly.analysis.wind_symmetry import wind_velocity_from_direction
    assert sideslip.flow_sideslip_deg(30.0, 40.0, [0.0, 0.0, 0.0]) == 0.0
    to_right = wind_velocity_from_direction(90.0, 5.0)        # blows towards +Z
    flow = sideslip.flow_sideslip_deg(30.0, 40.0, to_right)
    assert flow == pytest.approx(-np.degrees(np.arctan2(5.0, 30.0 * np.cos(np.radians(40.0)))))


def test_in_a_crosswind_the_best_javelin_points_into_the_airflow():
    row = sideslip.wind_direction_optimum(90.0, "bestbartlett1988")
    assert row["valid"] and row["sideslip_opt_deg"] < -10.0
    assert abs(row["air_sideslip_deg"]) < 0.5
    assert row["gain_vs_straight_m"] > 0.3
