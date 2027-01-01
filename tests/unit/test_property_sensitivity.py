"""Tests for javelin property sensitivity sweeps (Task 5)."""

import numpy as np
import pytest

from pyfly.implements.javelin.studies.property_sensitivity import (
    build_variant_shell,
    sweep_parameter,
)


def _nominal():
    return build_variant_shell("mass_scale", 1.0)


def test_mass_variant_hits_wa_limits():
    nominal = build_variant_shell("mass_scale", 1.0)
    lo = build_variant_shell("mass_scale", 0.800 / nominal.mass)
    assert abs(nominal.mass - 0.810) < 0.0005
    assert abs(lo.mass - 0.800) < 1e-9                 # rule minimum


def test_length_variant_hits_wa_limits_and_holds_mass():
    base = _nominal()
    lo = build_variant_shell("length_scale", 2.60 / 2.620)
    hi = build_variant_shell("length_scale", 2.70 / 2.620)
    assert abs(lo.length - 2.60) < 1e-6
    assert abs(hi.length - 2.70) < 1e-6
    # Densities are globally compensated so only the length varies.
    assert abs(lo.mass - base.mass) < 1e-6
    assert abs(hi.mass - base.mass) < 1e-6


def test_com_shift_reaches_wa_targets_with_mass_held():
    base = _nominal()
    for target in (0.90, 0.9134, 1.06):
        s = build_variant_shell("com_shift", target)
        assert abs(s.com_from_tip - target) < 1e-4
        assert abs(s.mass - base.mass) < 1e-6


def test_inertia_scale_hits_targets_holding_mass_and_com():
    base = _nominal()
    for k in (0.9, 1.1):
        s = build_variant_shell("inertia_scale", k)
        assert abs(s.I_perp - k * base.I_perp) < 1e-6 * base.I_perp
        # Mass and COM are conserved exactly by the 3-group redistribution.
        assert abs(s.mass - base.mass) < 1e-6
        assert abs(s.com_from_tip - base.com_from_tip) < 1e-6


def test_unknown_parameter_raises():
    with pytest.raises(ValueError):
        build_variant_shell("density_scale", 1.0)


def test_sweep_returns_three_valid_rows_per_parameter():
    df = sweep_parameter(
        "mass_scale", [1.0, 1.0025, 1.00625], _nominal(),
    )
    assert len(df) == 3
    assert list(df["parameter"]) == ["mass_scale"] * 3
    assert df["valid"].all()
    assert np.isfinite(df["tip_range_m"]).all()
    assert np.isfinite(df["alpha_max_deg"]).all()
    # Sweep runs at the nominal still-air optimum (v0=30, theta=43.2, alpha=0.4).
    assert (df["tip_range_m"] > 80.0).all()
