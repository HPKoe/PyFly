"""
Unit tests for Javelin class.
"""

import pytest
import numpy as np
from pyfly.implements.javelin.javelin_class import Javelin
from pyfly.implements.javelin.segments import mens_competition_javelin
from pyfly.implements.javelin.hollow_shell import JavelinHollowShell


class TestJavelinTransforms:
    def test_world_body_world_roundtrip(self, sample_javelin):
        """Transform vector world->body->world should recover original."""
        v_world = np.array([1.0, 2.0, 3.0])
        v_body = sample_javelin.world_to_body(v_world)
        v_world_recovered = sample_javelin.body_to_world(v_body)
        assert np.allclose(v_world, v_world_recovered, atol=1e-12)
    
    def test_body_world_body_roundtrip(self, sample_javelin):
        """Transform vector body->world->body should recover original."""
        v_body = np.array([1.0, 2.0, 3.0])
        v_world = sample_javelin.body_to_world(v_body)
        v_body_recovered = sample_javelin.world_to_body(v_world)
        assert np.allclose(v_body, v_body_recovered, atol=1e-12)
    
    def test_identity_orientation(self):
        """With identity orientation, body and world frames should align."""
        shell = JavelinHollowShell(mens_competition_javelin())
        jav = Javelin.from_hollow_shell(
            shell=shell,
            position=[0, 0, 0],
            velocity=[10, 0, 0],
            orientation=[1, 0, 0],  # along X
        )
        v_world = np.array([1, 0, 0])
        v_body = jav.world_to_body(v_world)
        # Body Z is along world X, so world X maps to body Z
        assert np.allclose(v_body, [0, 0, 1], atol=1e-12)


class TestAngleOfAttack:
    def test_aoa_zero_straight_flight(self, sample_javelin):
        """AoA should be zero when flying straight into wind."""
        # Set velocity along X, orientation along X
        sample_javelin.velocity = np.array([20.0, 0.0, 0.0])
        sample_javelin.rotation = Javelin(
            mass=0.8, length=2.6, com_from_front=1.0,
            I_parallel=0.01, I_perp=0.428,
            position=[0, 0, 0], velocity=[20, 0, 0],
            orientation=[1, 0, 0]
        ).rotation
        wind = np.array([0.0, 0.0, 0.0])
        aoa = sample_javelin.get_angle_of_attack(wind)
        assert aoa == pytest.approx(0.0, abs=1e-6)
    
    def test_aoa_known_angle(self):
        """AoA should match expected value for known orientation."""
        shell = JavelinHollowShell(mens_competition_javelin())
        # Orientation: 45 degrees up from horizontal (in XY plane)
        angle_rad = np.radians(45)
        orientation = [np.cos(angle_rad), np.sin(angle_rad), 0]
        jav = Javelin.from_hollow_shell(
            shell=shell,
            position=[0, 0, 0],
            velocity=[10, 0, 0],  # horizontal
            orientation=orientation,
        )
        wind = np.array([0.0, 0.0, 0.0])
        aoa = jav.get_angle_of_attack(wind)
        # Expected: 45 degrees between velocity (X) and orientation
        assert aoa == pytest.approx(np.radians(45), abs=1e-6)


class TestDragDirection:
    def test_drag_opposes_motion(self, sample_javelin):
        """Drag force should oppose relative wind."""
        from pyfly.implements.javelin.aerodynamics import drag_coefficient_men
        wind = np.array([0.0, 0.0, 0.0])
        area = 0.04725
        rho = 1.18
        v_air = sample_javelin.velocity - wind
        speed = np.linalg.norm(v_air)
        alpha = sample_javelin.get_angle_of_attack(wind)
        C_D = drag_coefficient_men(np.degrees(alpha))
        
        force_body, _ = sample_javelin.aerodynamic_forces(
            wind, rho, C_D, 0.0, area
        )
        # Transform to world to check direction
        force_world = sample_javelin.body_to_world(force_body)
        # Drag should have negative component along velocity direction
        v_dir = v_air / speed
        drag_power = np.dot(force_world, v_dir)
        assert drag_power < 0  # drag removes energy


class TestInertiaTensor:
    def test_inertia_tensor_symmetric(self, sample_javelin):
        """Inertia tensor should be symmetric."""
        I_world = sample_javelin.inertia_tensor_world()
        assert np.allclose(I_world, I_world.T, atol=1e-12)
    
    def test_inertia_tensor_positive_definite(self, sample_javelin):
        """Inertia tensor should be positive definite."""
        I_world = sample_javelin.inertia_tensor_world()
        eigenvalues = np.linalg.eigvalsh(I_world)
        assert all(eigenvalues > 0)


class TestConstructors:
    def test_from_hollow_shell(self):
        """from_hollow_shell should create valid javelin."""
        shell = JavelinHollowShell(mens_competition_javelin())
        jav = Javelin.from_hollow_shell(
            shell=shell,
            position=[0, 0, 0],
            velocity=[10, 0, 0],
            orientation=[1, 0, 0],
        )
        assert jav.mass == pytest.approx(shell.mass)
        assert jav.length == pytest.approx(shell.length)
        assert jav.com_from_front == pytest.approx(shell.com_from_tip)
        assert jav.I_perp == pytest.approx(shell.I_perp)
    
    def test_from_legacy_defaults(self):
        """from_legacy_defaults should use hardcoded values."""
        jav = Javelin.from_legacy_defaults(
            position=[0, 0, 0],
            velocity=[10, 0, 0],
            orientation=[1, 0, 0],
        )
        assert jav.mass == 0.814
        assert jav.I_perp == 0.428


class TestLiftDirection:
    @pytest.mark.parametrize("alpha,sign", [(10.0, 1.0), (-10.0, -1.0)])
    def test_lift_acts_in_the_pitch_plane(self, alpha, sign):
        """Nose above the airflow lifts up, never sideways."""
        axis = np.radians(alpha)
        jav = Javelin.from_hollow_shell(
            JavelinHollowShell(mens_competition_javelin()),
            position=[0, 2, 0], velocity=[25, 0, 0],
            orientation=[np.cos(axis), np.sin(axis), 0])
        force, _ = jav.aerodynamic_forces_world(np.zeros(3), 1.18, 0.0, 0.1, 0.04725)
        lift = 0.5 * 1.18 * 25**2 * 0.04725 * 0.1
        assert np.allclose(force, [0.0, sign * lift, 0.0], atol=1e-12)

    def test_matches_the_flight_model(self, sample_javelin):
        from pyfly.implements.javelin.aerodynamics import (
            aerodynamic_forces_and_moments, compute_aerodynamic_state,
            drag_coefficient_men, lift_coefficient_men)
        from pyfly.implements.javelin.params import REFERENCE_AREA, RHO_AIR
        wind = np.array([1.0, 0.5, -3.0])
        alpha = compute_aerodynamic_state(sample_javelin, wind)["alpha_deg"]
        got = sample_javelin.aerodynamic_forces(
            wind, RHO_AIR, drag_coefficient_men(alpha), lift_coefficient_men(alpha),
            REFERENCE_AREA)
        assert np.allclose(got, aerodynamic_forces_and_moments(sample_javelin, wind))


def test_javelin_does_not_share_the_callers_arrays():
    pos, vel, omega = np.zeros(3), np.array([10.0, 0, 0]), np.zeros(3)
    jav = Javelin.from_legacy_defaults(pos, vel, [1, 0, 0], angular_velocity_body=omega)
    jav.position += 1.0
    jav.velocity += 1.0
    jav.angular_velocity_body += 1.0
    assert np.all(pos == 0) and np.all(vel == [10, 0, 0]) and np.all(omega == 0)


def test_roll_angle_follows_the_right_hand_rule():
    args = ([0, 0, 0], [10, 0, 0], [0.6, 0.8, 0.0])
    x0 = Javelin.from_legacy_defaults(*args).rotation_matrix[:, 0]
    jav = Javelin.from_legacy_defaults(*args, roll_angle=0.3)
    x1 = jav.rotation_matrix[:, 0]
    assert np.dot(np.cross(x0, x1), jav.orientation) == pytest.approx(np.sin(0.3))


def test_matrix_orientation_accepts_nested_lists():
    matrix = [[0.0, 0.0, 1.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]
    jav = Javelin.from_legacy_defaults([0, 0, 0], [10, 0, 0], matrix)
    assert np.allclose(jav.rotation_matrix, matrix)
