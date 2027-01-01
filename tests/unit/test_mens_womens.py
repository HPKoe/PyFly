"""Tests for men's vs women's comparison (Task 6)."""

from pyfly.implements.javelin.studies.mens_womens import compare_parameters, compare_flights
from pyfly.implements.javelin.hollow_shell import JavelinHollowShell
from pyfly.implements.javelin.segments import womens_competition_javelin
from pyfly.implements.javelin.range_optimizer import maximize_range
from pyfly.implements.javelin import params


def test_parameters_match_world_athletics_windows():
    df = compare_parameters().set_index("parameter")
    assert 0.8095 <= df.loc["mass", "mens"] <= 0.8105   # men: 810 g (rule minimum 800 g)
    assert 0.595 <= df.loc["mass", "womens"] <= 0.605   # women: 600 g ±5 g
    assert 2.60 <= df.loc["length", "mens"] <= 2.70
    assert 2.20 <= df.loc["length", "womens"] <= 2.30


def test_both_sexes_fly_validly_at_reference_case():
    df = compare_flights()
    assert set(df["sex"]) == {"men", "women"}
    assert df["valid"].all()


def test_maximize_range_propagates_coefficient_functions():
    """Without propagation the women's optimum would use men's C_D/C_L."""
    w_shell = JavelinHollowShell(womens_competition_javelin())
    grid = {"theta_bounds": (38, 46), "alpha_bounds": (-4, 4),
            "grid_theta_step": 4.0, "grid_alpha_step": 4.0}
    men_coeffs = maximize_range(30.0, shell=w_shell, **grid)  # legacy: men's C_D/C_L
    women_coeffs = maximize_range(
        30.0, shell=w_shell, **grid,
        drag_coeff_func=params.drag_coefficient_women,
        lift_coeff_func=params.lift_coefficient_women,
    )
    # Same shell, different aerodynamics -> different optimum.
    assert men_coeffs["range_opt"] != women_coeffs["range_opt"]
    assert (
        men_coeffs["theta_opt"] != women_coeffs["theta_opt"]
        or men_coeffs["alpha_opt"] != women_coeffs["alpha_opt"]
    )
