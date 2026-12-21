"""Tests for the 28-athlete validation analysis (Task 4)."""

import numpy as np
import pytest

from javelin.analysis.athlete_validation import (
    simulate_athlete,
    run_validation,
)
from javelin.data.processor import simulate_launch
from javelin.dynamics.flight import simulate_release


def _row(**overrides):
    base = {
        "label": "TEST_01",
        "v0": 25.0,
        "theta": 35.0,          # velocity elevation [deg]
        "axis_elevation": 38.0,   # measured body-axis elevation gamma [deg]
        "axis_yaw": 0.0,        # no sideways angle
        "release_height": 1.8,
        "pitch_rate": 0.35,     # nose rising [rad/s]
        "range_simple": 40.0,
    }
    base.update(overrides)
    return base


def test_simulate_athlete_uses_alpha_as_gamma_minus_theta():
    """alpha must be gamma - theta, not the raw axis elevation (legacy double count)."""
    row = _row()
    out = simulate_athlete(row["label"], row)

    assert out["alpha_deg"] == pytest.approx(3.0, abs=1e-9)  # 38 - 35

    # Range must match a direct call with alpha = gamma - theta.
    expected = simulate_release(
        row["v0"], row["theta"], 3.0,
        release_height=row["release_height"], omega_pitch=row["pitch_rate"],
        dt=0.002, t_max=10.0, ground_reference="tip",
    )
    assert out["range_tip"] == pytest.approx(expected["tip_distance"], rel=1e-9)

    # ...and must NOT match the legacy double-counted call (alpha = gamma).
    legacy = simulate_release(
        row["v0"], row["theta"], row["axis_elevation"],
        release_height=row["release_height"], omega_pitch=row["pitch_rate"],
        dt=0.002, t_max=10.0, ground_reference="tip",
    )
    assert out["range_tip"] != pytest.approx(legacy["tip_distance"], rel=1e-6)


def test_run_validation_on_real_dataset():
    """All 28 athletes: valid flights, physical ranges, coherent vs parabolic."""
    out = run_validation()

    assert len(out) == 28
    assert out["valid"].all(), out.loc[~out["valid"], "reasons"].tolist()

    # Alpha is gamma - theta in every row.
    assert np.allclose(out["alpha_deg"], out["gamma_deg"] - out["theta_deg"])

    # Tip range within physical bounds for measured release speeds.
    assert out["range_tip"].between(20.0, 70.0).all()

    # AoA never leaves the model validity envelope.
    assert (out["alpha_max_deg"] <= 90.0).all()

    # Coherence with the parabolic range: within 2 m, except for JN_03
    # (3.1 m: nose rising fast and pointing 11 deg to the side at release) and
    # MV_01 (2.2 m: nose pointing 20 deg to the side).
    gap = (out["range_tip"] - out["range_projectile"]).abs()
    assert out.loc[gap > 2.0, "label"].tolist() == ["JN_03", "MV_01"]
    assert gap.max() < 3.5

    # Every row carries its provenance inputs.
    assert (out["v0"] > 0).all()
    assert out["label"].is_unique


def test_sideways_angle_reaches_the_simulation():
    straight, right, left = (
        simulate_launch(_row(axis_yaw=yaw))["impact_state"] for yaw in (0.0, 10.0, -10.0))
    # The lift follows the nose: drift to its side, mirrored for the other side.
    assert abs(straight[2]) < 1e-9
    assert right[2] > 0.05
    assert left[2] == pytest.approx(-right[2], abs=1e-6)
    assert left[0] == pytest.approx(right[0], abs=1e-6)
