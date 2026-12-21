"""
Unit tests for aerodynamics module.
"""

import pytest
import numpy as np
from pyfly.implements.javelin.aerodynamics import (
    drag_coefficient_men, lift_coefficient_men,
    drag_coefficient_women, lift_coefficient_women,
    moment_coefficient_men, compute_aerodynamic_state,
    aerodynamic_forces_and_moments,
)
from pyfly.implements.javelin.javelin_class import Javelin
from pyfly.implements.javelin.segments import mens_competition_javelin
from pyfly.implements.javelin.hollow_shell import JavelinHollowShell


class TestCoefficientFunctions:
    def test_drag_positive(self):
        """Drag coefficient should be positive for all angles."""
        for alpha in np.linspace(-30, 30, 13):
            C_D = drag_coefficient_men(alpha)
            assert C_D > 0, f"C_D negative at alpha={alpha}"
    
    def test_lift_zero_at_zero(self):
        """A symmetric body aligned with the airflow has no lift."""
        assert lift_coefficient_men(0.0) == 0.0
        assert lift_coefficient_women(0.0) == 0.0

    def test_lift_increases_with_angle(self):
        """Lift coefficient should generally increase with attack angle (for small angles)."""
        C_L_0 = lift_coefficient_men(0.0)
        C_L_5 = lift_coefficient_men(5.0)
        C_L_10 = lift_coefficient_men(10.0)
        assert C_L_5 > C_L_0
        assert C_L_10 > C_L_5
    
    def test_moment_coefficient_sign(self):
        """Moment coefficient should be negative for positive lift (nose-down).
        
        CP is aft of COM (towards tail), so d_CP = COM - L/2 < 0.
        C_M = C_L * d_CP / L, therefore C_M has opposite sign to C_L.
        """
        C_M = moment_coefficient_men(10.0)
        C_L = lift_coefficient_men(10.0)
        # For CL > 0, CM should be < 0 (nose-down, restoring)
        assert (C_M < 0) and (C_L > 0), (
            f"Expected CM < 0 (nose-down) when CL > 0, got CM={C_M:.6f}, CL={C_L:.6f}"
        )
    
    def test_women_drag_positive(self):
        """Women's drag coefficient should be positive."""
        for alpha in np.linspace(-30, 30, 13):
            C_D = drag_coefficient_women(alpha)
            assert C_D > 0, f"C_D_women negative at alpha={alpha}"


class TestAerodynamicState:
    def test_zero_wind_zero_speed(self, sample_javelin):
        """Zero speed should return zero state."""
        sample_javelin.velocity = np.zeros(3)
        wind = np.zeros(3)
        state = compute_aerodynamic_state(sample_javelin, wind)
        assert state["speed"] == 0.0
        assert state["alpha_total"] == 0.0
    
    def test_aoa_calculation(self, sample_javelin):
        """AoA should be computed correctly from orientation and velocity."""
        # Set velocity along X, orientation at 45 degrees
        angle_rad = np.radians(45)
        sample_javelin.velocity = np.array([10, 0, 0])
        sample_javelin.rotation = Javelin(
            mass=0.8, length=2.6, com_from_front=1.0,
            I_parallel=0.01, I_perp=0.428,
            position=[0, 0, 0], velocity=[10, 0, 0],
            orientation=[np.cos(angle_rad), np.sin(angle_rad), 0]
        ).rotation
        wind = np.zeros(3)
        state = compute_aerodynamic_state(sample_javelin, wind)
        assert state["alpha_total"] == pytest.approx(np.radians(45), abs=1e-6)


class TestAerodynamicForces:
    def test_drag_force_direction(self, sample_javelin):
        """Drag force should oppose relative wind."""
        wind = np.zeros(3)
        force_body, moment_body = aerodynamic_forces_and_moments(
            sample_javelin, wind, use_men_coefficients=True
        )
        # Transform to world
        force_world = sample_javelin.body_to_world(force_body)
        v_air = sample_javelin.velocity - wind
        speed = np.linalg.norm(v_air)
        v_dir = v_air / speed
        # Drag should have negative power (oppose motion)
        drag_power = np.dot(force_world, v_dir)
        assert drag_power < 0
    
    def test_zero_speed_zero_force(self, sample_javelin):
        """Zero speed should produce zero aerodynamic force."""
        sample_javelin.velocity = np.zeros(3)
        wind = np.zeros(3)
        force_body, moment_body = aerodynamic_forces_and_moments(
            sample_javelin, wind, use_men_coefficients=True
        )
        assert np.allclose(force_body, 0.0)
        assert np.allclose(moment_body, 0.0)
    
    def test_moment_from_cp_offset(self, sample_javelin):
        """Pitching moment should arise from CP offset."""
        wind = np.zeros(3)
        force_body, moment_body = aerodynamic_forces_and_moments(
            sample_javelin, wind, use_men_coefficients=True
        )
        # Moment should be non-zero due to CP offset
        assert np.linalg.norm(moment_body) > 0


@pytest.mark.parametrize("alpha", [1.0, 5.0, 30.0, 60.0])
def test_moment_coefficient_matches_the_simulated_moment(alpha):
    """C_M must contain lift and drag, like the moment used in flight."""
    from pyfly.implements.javelin import params
    from pyfly.implements.javelin.aerodynamics import aero_force_moment
    axis = np.radians(alpha)
    _, moment, info = aero_force_moment(
        [1, 0, 0], [np.cos(axis), np.sin(axis), 0], 1.18, params.REFERENCE_AREA,
        drag_coefficient_men, lift_coefficient_men, params.CP_OFFSET, speed=30.0)
    expected = moment_coefficient_men(alpha) * info["q"] * params.LENGTH
    assert np.linalg.norm(moment) == pytest.approx(-expected, rel=1e-9)


def test_dynamic_pressure_uses_the_given_density(sample_javelin):
    speed = np.linalg.norm(sample_javelin.velocity)
    state = compute_aerodynamic_state(sample_javelin, np.zeros(3), air_density=1.0)
    assert state["q"] == pytest.approx(0.5 * speed**2)
