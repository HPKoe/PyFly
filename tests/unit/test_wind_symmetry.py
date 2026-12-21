"""Tests for wind mirror-symmetry analysis helpers (Task 2)."""

import numpy as np
import pandas as pd

from javelin.analysis.wind_symmetry import (
    wind_velocity_from_direction,
    mirror_phi,
    check_mirror_symmetry,
)


def test_headwind_and_crosswind_directions():
    assert np.allclose(wind_velocity_from_direction(0, 5.0), [-5, 0, 0])
    assert np.allclose(wind_velocity_from_direction(90, 5.0), [0, 0, 5])
    assert np.allclose(wind_velocity_from_direction(270, 5.0), [0, 0, -5])


def test_mirror_phi():
    # Lateral reflection z -> -z maps wind azimuth phi to -phi (mod 360).
    assert mirror_phi(0.0) == 0.0
    assert mirror_phi(30.0) == 330.0
    assert mirror_phi(200.0) == 160.0  # (360 - 200) % 360


def test_check_mirror_symmetry_passes_for_symmetric_data():
    phis = np.arange(0, 360, 30.0)
    df = pd.DataFrame({
        "phi_deg": phis,
        "range_opt": [60.0 + 3 * np.cos(np.radians(p)) for p in phis],
        "lateral_drift_z_m": [2.0 * np.sin(np.radians(p)) for p in phis],
    })
    assert check_mirror_symmetry(df) == []


def test_check_mirror_symmetry_flags_broken_pair():
    df = pd.DataFrame({
        "phi_deg": [30.0, 330.0],
        "range_opt": [60.0, 71.8],   # old-model style 11.8 m break
        "lateral_drift_z_m": [1.0, 0.9],
    })
    fails = check_mirror_symmetry(df)
    assert len(fails) == 1 and "30" in fails[0]


def test_check_mirror_symmetry_requires_no_drift_in_head_and_tailwind():
    df = pd.DataFrame({
        "phi_deg": [0.0, 180.0],
        "range_opt": [60.0, 61.0],
        "lateral_drift_z_m": [0.0, 0.3],
    })
    fails = check_mirror_symmetry(df)
    assert len(fails) == 1 and "180" in fails[0]


def test_check_mirror_symmetry_flags_missing_values():
    df = pd.DataFrame({
        "phi_deg": [30.0, 330.0],
        "range_opt": [60.0, np.nan],
        "lateral_drift_z_m": [1.0, -1.0],
    })
    assert len(check_mirror_symmetry(df)) == 1
