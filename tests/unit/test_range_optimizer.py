"""
Unit tests for range optimizer.
"""

import pytest
import numpy as np
from pyfly.implements.javelin.range_optimizer import (
    _compute_range_single, _grid, maximize_range, simple_projectile_range,
)

# Coarse grid for fast tests (5x5 = 25 evaluations instead of 35x31 = 1085)
_COARSE_GRID = {"grid_theta_step": 5.0, "grid_alpha_step": 5.0}


class TestSimpleProjectileRange:
    def test_horizontal_launch(self):
        """Horizontal launch from height h should give range v0*sqrt(2h/g)."""
        v0 = 20.0
        theta_deg = 0.0
        height = 1.8
        g = 9.81
        
        range_val = simple_projectile_range(v0, theta_deg, height, g)
        
        # Analytical: t_flight = sqrt(2h/g), range = v0 * t_flight
        t_flight = np.sqrt(2 * height / g)
        expected_range = v0 * t_flight
        assert range_val == pytest.approx(expected_range, rel=1e-6)
    
    def test_45_degree_launch(self):
        """45 degree launch should give maximum range for given v0 (no air)."""
        v0 = 20.0
        height = 0.0
        g = 9.81
        
        range_45 = simple_projectile_range(v0, 45.0, height, g)
        range_30 = simple_projectile_range(v0, 30.0, height, g)
        range_60 = simple_projectile_range(v0, 60.0, height, g)
        
        # 45 degrees should be maximum (or close) for zero height
        assert range_45 >= range_30
        assert range_45 >= range_60
    
    def test_zero_height_zero_angle(self):
        """Zero height and zero angle should give zero range."""
        range_val = simple_projectile_range(10.0, 0.0, 0.0)
        assert range_val == pytest.approx(0.0)


@pytest.fixture(scope="module")
def result_20():
    """One optimisation at 20 m/s, shared by several tests."""
    return maximize_range(v0=20.0, **_COARSE_GRID)


class TestMaximizeRange:
    def test_maximize_range_returns_valid_result(self, result_20):
        """maximize_range should return a dictionary with expected keys."""
        result = result_20

        assert isinstance(result, dict)
        assert "theta_opt" in result
        assert "alpha_opt" in result
        assert "range_opt" in result
        assert "success" in result
        assert result["success"] is True

    def test_optimal_range_positive(self, result_20):
        """Optimal range should be positive."""
        result = result_20
        assert result["range_opt"] > 0

    def test_optimal_theta_reasonable(self, result_20):
        """Optimal theta should be in reasonable range (15-50 degrees)."""
        result = result_20
        assert 15 <= result["theta_opt"] <= 50

    def test_higher_speed_gives_longer_range(self):
        """Higher release speed should give longer range."""
        result_low = maximize_range(v0=24.0, **_BOX)
        result_high = maximize_range(v0=28.0, **_BOX)
        assert result_high["range_opt"] > result_low["range_opt"]

    def test_range_vs_simple_projectile(self, result_20):
        """6-DOF range stays near the projectile range at 20 m/s.

        Drag shortens the flight, lift extends it; with the standard model
        the javelin flies about 3 % further than in a vacuum.
        """
        v0 = 20.0
        result = result_20
        
        # Simple projectile range at optimal angle (approx 35-40 deg)
        theta_opt = result["theta_opt"]
        height = 1.8
        simple_range = simple_projectile_range(v0, theta_opt, height)
        
        assert 1.0 < result["range_opt"] / simple_range < 1.15


# Small box around the still-air optimum, to keep the tests fast.
_BOX = {"theta_bounds": (36, 44), "alpha_bounds": (-12, -5),
        "grid_theta_step": 4.0, "grid_alpha_step": 2.0}


def test_each_release_height_is_optimised():
    """A higher release gives more range, and the result fits that height."""
    from pyfly.implements.javelin.flight import simulate_release
    low, high = (maximize_range(30.0, release_height=h, **_BOX) for h in (1.0, 3.0))
    assert high["range_opt"] > low["range_opt"] + 0.5
    for h, opt in ((1.0, low), (3.0, high)):
        res = simulate_release(30.0, opt["theta_opt"], opt["alpha_opt"],
                               release_height=h, dt=0.001)
        assert opt["range_opt"] == pytest.approx(res["tip_distance"], abs=0.05)


def test_pitch_rate_reaches_the_simulation():
    still = maximize_range(30.0, **_BOX)
    rising = maximize_range(30.0, omega_pitch=0.5, **_BOX)
    assert abs(rising["range_opt"] - still["range_opt"]) > 0.05


@pytest.mark.parametrize("spin", [50.0, 100.0, 150.0])
def test_spin_does_not_create_range(spin):
    """The javelin is so thin that spin has practically no effect on range."""
    still, spinning = (
        _compute_range_single(30.0, 45.0, 0.0, w, 0.0, None, 9.81267)
        for w in (0.0, spin))
    assert spinning == pytest.approx(still, abs=0.05)


def test_invalid_flights_do_not_count():
    """Steep nose-up throw in a tailwind that lands tail-first."""
    from pyfly.implements.javelin.flight import simulate_release
    wind = [10.0, 0.0, 0.0]
    invalid = [(th, al) for th in (15, 30, 45) for al in (15, 20, 25)
               if simulate_release(20.0, th, al, wind_velocity=wind,
                                   dt=0.02)["out_of_validity"]]
    assert invalid, "the case must contain an invalid flight"
    for th, al in invalid:
        assert _compute_range_single(20.0, th, al, 0.0, 0.0, None, 9.81267,
                                     wind_velocity=wind) == -1.0


@pytest.mark.parametrize("bounds,step", [((-15, 25), 3.0), ((15, 50), 1.0),
                                         ((15, 50), 5.0), ((0, 1), 0.1)])
def test_grid_stays_inside_its_bounds(bounds, step):
    grid = _grid(bounds, step)
    assert grid[0] == bounds[0] and grid[-1] == bounds[1]
    assert np.all(np.diff(grid) > 1e-6) and np.diff(grid).max() <= step + 1e-9


def test_programming_errors_are_not_hidden():
    def broken(alpha):
        raise TypeError("wrong coefficient function")
    with pytest.raises(TypeError):
        maximize_range(30.0, drag_coeff_func=broken, **_BOX)


def test_numerical_breakdown_counts_as_failed_flight():
    def overflow(alpha):
        raise OverflowError
    assert _compute_range_single(30.0, 40.0, 0.0, 0.0, 0.0, None, 9.81267,
                                 drag_coeff_func=overflow) == -1.0


def test_refinement_never_loses_to_the_grid(result_20):
    assert result_20["range_opt"] >= result_20["grid_range"]


def test_optimum_does_not_depend_on_the_starting_grid():
    a = maximize_range(30.0, **_BOX)
    b = maximize_range(30.0, **{**_BOX, "theta_bounds": (37, 45),
                                "grid_theta_step": 3.0, "grid_alpha_step": 1.0})
    assert a["theta_opt"] == pytest.approx(b["theta_opt"], abs=0.1)
    assert a["alpha_opt"] == pytest.approx(b["alpha_opt"], abs=0.2)
    assert a["range_opt"] == pytest.approx(b["range_opt"], abs=1e-3)


def test_optimum_beats_its_neighbours():
    """Reference from plain simulations, without the optimizer."""
    opt = maximize_range(30.0, **_BOX)
    for d_theta, d_alpha in [(1, 0), (-1, 0), (0, 1), (0, -1), (2, -1), (-2, 1)]:
        r = _compute_range_single(30.0, opt["theta_opt"] + d_theta,
                                  opt["alpha_opt"] + d_alpha, 0.0, 0.0, None,
                                  9.81267, dt=0.005)
        assert opt["range_opt"] > r


def test_no_valid_flight_is_reported():
    opt = maximize_range(30.0, theta_bounds=(-10, -5), alpha_bounds=(0, 1),
                         grid_theta_step=5.0, grid_alpha_step=1.0)
    assert opt["success"] is False and np.isnan(opt["range_opt"])


def test_release_speed_falls_with_the_angle():
    from pyfly.implements.javelin.range_optimizer import release_speed
    assert release_speed(30.0, 35.0, 0.127) == 30.0
    assert release_speed(30.0, 45.0, 0.127) == pytest.approx(28.73)
    assert release_speed(30.0, 45.0) == 30.0


def test_falling_speed_moves_the_optimum_to_flatter_throws():
    fixed = maximize_range(30.0, **_BOX)
    falling = maximize_range(30.0, speed_per_degree=0.127,
                             **{**_BOX, "theta_bounds": (26, 38)})
    assert falling["theta_opt"] < fixed["theta_opt"] - 2.0


def test_model_is_passed_to_the_simulation():
    from pyfly.implements.javelin.flight import simulate_release
    opt = maximize_range(30.0, model="hubbard1987", theta_bounds=(34, 40),
                         alpha_bounds=(-6, -2), grid_theta_step=3.0,
                         grid_alpha_step=2.0)
    res = simulate_release(30.0, opt["theta_opt"], opt["alpha_opt"],
                           model="hubbard1987", dt=0.005)
    assert opt["range_opt"] == pytest.approx(res["tip_distance"], abs=1e-9)
    assert opt["range_opt"] > 99.0
