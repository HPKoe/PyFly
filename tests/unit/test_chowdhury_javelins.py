"""The javelins of Chowdhury et al. (2013) fly with their own data and COM."""

import pytest

from pyfly.implements.javelin.studies import chowdhury_javelins


def test_each_javelin_finds_a_valid_optimum():
    row = chowdhury_javelins._case("hart", "chowdhury2013_hart", 0.0)
    assert row["valid"] and 85.0 < row["tip_distance_m"] < 100.0
    assert row["com_from_tip"] == pytest.approx(1.053, abs=1e-6)
    assert row["alpha_max_deg"] < 30.0
