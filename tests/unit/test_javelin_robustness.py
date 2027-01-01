"""Javelin robustness with a fixed optimum and few repetitions."""

from pyfly.implements.javelin.studies import robustness


def test_errors_cost_range_on_average():
    opt = {"theta_opt": 36.87, "alpha_opt": -4.81}
    row = robustness.spread("hubbard1987", (1.0, 1.0), n=12, optimum=opt)
    assert row["mean"] < row["nominal"] and row["std"] > 0.0
    assert row["invalid"] == 0.0 and row["model"] == "hubbard1987"
