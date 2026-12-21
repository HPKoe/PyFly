"""
Unit tests for 6-DOF equations of motion.

All quaternions use the scalar-last convention [x, y, z, w] matching
:class:`scipy.spatial.transform.Rotation`.
"""

import pytest
import numpy as np
from javelin.dynamics.equations_6dof import (
    compute_state_derivative, _quat_multiply, _quat_conjugate,
    extract_state_from_javelin, update_javelin_from_state,
)
from javelin.physics.javelin_class import Javelin
from javelin.geometry.segments import mens_competition_javelin
from javelin.geometry.hollow_shell import JavelinHollowShell


class TestQuaternionMath:
    def test_quat_multiply_associative(self):
        """Quaternion multiplication (Hamilton) is associative."""
        q1 = np.array([0.5, 0.5, 0.5, 0.5])  # arbitrary unit quat [x,y,z,w]
        q2 = np.array([0.0, 1.0, 0.0, 0.0])
        q3 = np.array([0.0, 0.0, 1.0, 0.0])

        lhs = _quat_multiply(_quat_multiply(q1, q2), q3)
        rhs = _quat_multiply(q1, _quat_multiply(q2, q3))
        assert np.allclose(lhs, rhs, atol=1e-12)

    def test_quat_conjugate_inverse(self):
        """Conjugate of unit quaternion gives inverse (q * conj(q) = identity)."""
        q = np.array([0.70710678, 0.0, 0.0, 0.70710678])  # 90° about X [x,y,z,w]
        q_conj = _quat_conjugate(q)
        product = _quat_multiply(q, q_conj)
        # Identity in [x,y,z,w] = [0, 0, 0, 1]
        assert np.allclose(product, [0, 0, 0, 1], atol=1e-4)

    def test_quat_multiply_identity(self):
        """Multiplying by identity should not change the quaternion."""
        q = np.array([0.5, 0.5, 0.5, 0.5])  # [x,y,z,w]
        identity = np.array([0, 0, 0, 1])     # scalar-last identity
        result = _quat_multiply(q, identity)
        assert np.allclose(result, q, atol=1e-12)


class TestStateDerivative:
    def test_gravity_only(self, sample_state):
        """With no aerodynamics, only gravity should act."""
        mass = 0.8
        I_perp = 0.428
        I_parallel = 0.01

        dstate = compute_state_derivative(
            0.0, sample_state, mass, I_perp, I_parallel,
            gravity=9.81, aero_forces_func=None
        )

        # Acceleration should be -g in Y direction
        assert dstate[3] == pytest.approx(0.0)  # dvx/dt
        assert dstate[4] == pytest.approx(-9.81)  # dvy/dt
        assert dstate[5] == pytest.approx(0.0)  # dvz/dt

    def test_constant_force_no_gravity(self, sample_state):
        """Constant force should produce constant acceleration."""
        mass = 1.0
        I_perp = 0.1
        I_parallel = 0.01

        # Constant force in X direction
        def constant_force(state):
            return np.array([10.0, 0.0, 0.0]), np.zeros(3)

        dstate = compute_state_derivative(
            0.0, sample_state, mass, I_perp, I_parallel,
            gravity=0.0, aero_forces_func=constant_force
        )

        # Acceleration should be F/m = 10 m/s² in X
        assert dstate[3] == pytest.approx(10.0)
        assert dstate[4] == pytest.approx(0.0)
        assert dstate[5] == pytest.approx(0.0)

    def test_zero_torque_zero_angular_acceleration(self, sample_state):
        """Zero torque should produce zero angular acceleration."""
        mass = 0.8
        I_perp = 0.428
        I_parallel = 0.01

        dstate = compute_state_derivative(
            0.0, sample_state, mass, I_perp, I_parallel,
            gravity=9.81, aero_forces_func=None
        )

        # Angular acceleration should be zero
        assert dstate[10] == pytest.approx(0.0)
        assert dstate[11] == pytest.approx(0.0)
        assert dstate[12] == pytest.approx(0.0)

    def test_nan_protection(self):
        """State with NaN should return zero derivative."""
        state = np.full(13, np.nan)
        dstate = compute_state_derivative(
            0.0, state, 0.8, 0.428, 0.01,
            gravity=9.81, aero_forces_func=None
        )
        assert np.all(dstate == 0.0)


class TestStateExtraction:
    def test_extract_and_update_roundtrip(self, sample_javelin):
        """Extract state then update javelin should recover original state."""
        state0 = extract_state_from_javelin(sample_javelin)

        # Create a new javelin with different state
        shell = JavelinHollowShell(mens_competition_javelin())
        jav2 = Javelin.from_hollow_shell(
            shell=shell,
            position=[10, 10, 10],
            velocity=[5, 5, 5],
            orientation=[0, 0, 0, 1],  # identity quaternion [x,y,z,w]
        )

        # Update jav2 from state0
        update_javelin_from_state(jav2, state0)

        # Check that jav2 now matches sample_javelin
        assert np.allclose(jav2.position, sample_javelin.position)
        assert np.allclose(jav2.velocity, sample_javelin.velocity)
        assert np.allclose(jav2.angular_velocity_body, sample_javelin.angular_velocity_body)
        # Quaternion might differ by sign, so check rotation matrix
        assert np.allclose(jav2.rotation_matrix, sample_javelin.rotation_matrix, atol=1e-10)


def test_derivative_leaves_the_state_alone_and_uses_a_unit_quaternion():
    """A scaled quaternion is the same rotation, so it gives the same forces."""
    state = np.zeros(13)
    state[0:6] = [0.0, 2.0, 0.0, 20.0, 5.0, 1.0]
    state[6:10] = [0.5, 0.5, 0.5, 0.5]
    state[10:13] = [0.1, 0.2, 3.0]
    scaled = state.copy()
    scaled[6:10] *= 1.1
    before = scaled.copy()

    def force(_):
        return np.array([1.0, 2.0, 3.0]), np.zeros(3)

    a = compute_state_derivative(0.0, state, 0.8, 0.4, 0.01, aero_forces_func=force)
    b = compute_state_derivative(0.0, scaled, 0.8, 0.4, 0.01, aero_forces_func=force)
    assert np.array_equal(scaled, before)
    assert np.allclose(a, b, atol=1e-14)


def test_euler_equations_match_the_matrix_form():
    I_perp, I_par = 0.48, 0.01
    omega, moment = np.array([0.3, -0.7, 25.0]), np.array([0.2, -0.1, 0.05])
    state = np.zeros(13)
    state[6:10] = [0.0, 0.0, 0.0, 1.0]
    state[10:13] = omega
    d = compute_state_derivative(0.0, state, 0.8, I_perp, I_par,
                                 aero_forces_func=lambda s: (np.zeros(3), moment))
    inertia = np.diag([I_perp, I_perp, I_par])
    expected = np.linalg.solve(inertia, moment - np.cross(omega, inertia @ omega))
    assert np.allclose(d[10:13], expected, atol=1e-13)
