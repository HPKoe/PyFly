"""Tests for the wind study with the optimizer replaced by a fixed release."""

import numpy as np

from pyfly.implements.javelin.studies import wind_study

from pyfly.implements.javelin.flight import simulate_release

_REF_ANGLES = {"theta_opt": 43.2, "alpha_opt": 0.4}
REF = {**_REF_ANGLES, "range_opt": simulate_release(
    30.0, 43.2, 0.4, dt=wind_study.DT)["tip_distance"]}


def test_spin_and_pitch_rate_study():
    df = wind_study.angular_velocity_study(
        REF, omega_axial=[0.0, 50.0], omega_pitch=[0.0, 0.25])
    assert len(df) == 8 and df["valid"].all() and df["tip_first"].all()
    tip = df.set_index(["wind_case", "omega_axial", "omega_pitch"])["tip_distance_m"]
    # Spin has practically no effect, a pitch rate does.
    assert abs(tip["still", 50.0, 0.0] - tip["still", 0.0, 0.0]) < 0.02
    assert abs(tip["still", 0.0, 0.25] - tip["still", 0.0, 0.0]) > 0.1


def test_direction_without_optimum_is_marked_invalid(monkeypatch):
    nan = float("nan")
    monkeypatch.setattr(wind_study, "maximize_range", lambda *a, **k: {
        "theta_opt": nan, "alpha_opt": nan, "range_opt": nan, "grid_range": nan,
        "success": False, "n_evaluations": 1})
    row = wind_study.wind_direction_row(90.0, 5.0, REF)
    assert row["valid"] is False and np.isnan(row["lateral_drift_z_m"])


def test_validation_checks_pass_and_can_fail():
    assert all(ok for _, ok, _ in wind_study.validation_checks(REF))
    wrong = wind_study.validation_checks({**REF, "range_opt": REF["range_opt"] + 1.0})
    assert not wrong[0][1]
