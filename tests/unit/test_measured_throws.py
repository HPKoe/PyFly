"""Regression test: measured throws simulated with their release values
(studies.measured_throws, data/measured_throws.csv)."""

import pandas as pd
import pytest

from pyfly.implements.javelin.studies import measured_throws as mt

THROWS = mt.throws().set_index("throw", drop=False)
BEST = ["M1-1", "M1-2", "M1-3"]


def _error(name, model, with_yaw=True):
    row = mt.simulate(THROWS.loc[name], model, with_yaw)
    assert row["valid"], (name, model)
    return row["error_m"]


def test_data_file():
    assert len(THROWS) == 10
    assert not THROWS.loc[BEST, "d0_assumed"].any()
    assert THROWS.loc["K1", "d0"] == pytest.approx(THROWS.loc[BEST, "d0"].mean())


@pytest.mark.parametrize("name", BEST)
@pytest.mark.parametrize("model", ["best1995_a86", "meta"])
def test_standard_model_meets_the_tolerance_of_best_et_al(name, model):
    # Best et al. (1995) accept their own simulation with +-2.5 m.
    assert abs(_error(name, model)) <= mt.TOLERANCE_BEST
    assert abs(_error(name, model, with_yaw=False)) <= mt.TOLERANCE_BEST


def test_yaw_angle_changes_the_range_little():
    for name in BEST:
        assert abs(_error(name, "best1995_a86") - _error(name, "best1995_a86", False)) < 1.0


def test_hubbard1987_overestimates_systematically():
    # Best et al. (1995): simulations with the estimated data of Terauds are 10-15 % too long.
    assert all(_error(name, "hubbard1987") > 5.0 for name in BEST)


@pytest.mark.parametrize("name, model, limit_pct", [
    ("K1", "best1995_a86", 12.0), ("K2", "best1995_a86", 12.0), ("K3", "best1995_a86", 12.0),
    ("F1", "best1995_a91", 8.0), ("F2", "best1995_a91", 8.0), ("F3", "best1995_a91", 8.0),
    ("F4", "best1995_a91", 8.0)])
def test_throws_of_unknown_javelins_stay_in_a_spread(name, model, limit_pct):
    assert abs(_error(name, model)) <= limit_pct / 100.0 * THROWS.loc[name, "distance_m"]


def test_summary_marks_the_tolerance():
    rows = [mt.simulate(THROWS.loc[n], m) for n in BEST for m in ("best1995_a86", "hubbard1987")]
    table = mt.summary(pd.DataFrame(rows)).set_index("model")
    assert table.loc["best1995_a86", "within_best_tolerance"]
    assert not table.loc["hubbard1987", "within_best_tolerance"]
