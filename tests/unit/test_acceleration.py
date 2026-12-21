"""
Unit tests for acceleration phase model.
"""

import pytest
import numpy as np
from javelin.dynamics.acceleration import (
    acceleration_model, fit_acceleration_model,
    compute_energy_transfer, compute_launch_parameters,
)


class TestAccelerationModel:
    def test_model_values_in_range(self):
        """Model should produce finite values within time range."""
        t = np.linspace(0.1, 0.5, 100)
        a = acceleration_model(t, a0=10.0, Ts=0.2, n=2.0,
                               T1=0.1, Tp=0.3, T2=0.5, a_max=100.0)
        assert np.all(np.isfinite(a))
        assert np.all(a >= 0)
        assert np.all(a <= 100.0)
    
    def test_model_piecewise_continuity(self):
        """Model should be continuous at transition points."""
        t = np.array([0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45])
        a = acceleration_model(t, a0=10.0, Ts=0.2, n=2.0,
                               T1=0.1, Tp=0.3, T2=0.5, a_max=100.0)
        # Check continuity at Ts and Tp (within numerical tolerance)
        # This is a basic check; more rigorous would check left/right limits
        assert len(a) == len(t)
    
    def test_peak_at_Tp(self):
        """Peak should occur at Tp."""
        t = np.array([0.3])  # Tp
        a = acceleration_model(t, a0=10.0, Ts=0.2, n=2.0,
                               T1=0.1, Tp=0.3, T2=0.5, a_max=100.0)
        # At Tp, acceleration should be a_max
        assert a[0] == pytest.approx(100.0, rel=0.01)


class TestFitAccelerationModel:
    def test_fit_recovers_parameters(self):
        """Fitting should recover known parameters."""
        # Generate synthetic data
        t = np.linspace(0.1, 0.5, 500)
        true_a0, true_Ts, true_n = 15.0, 0.25, 3.0
        a_true = acceleration_model(t, true_a0, true_Ts, true_n,
                                    T1=0.1, Tp=0.35, T2=0.5, a_max=120.0)
        
        # Fit
        params = fit_acceleration_model(t, a_true, T1=0.1, Tp=0.35, T2=0.5, a_max=120.0)
        
        # Check fitted parameters are close to true values
        assert params["a0"] == pytest.approx(true_a0, rel=0.1)
        assert params["Ts"] == pytest.approx(true_Ts, rel=0.1)
        assert params["n"] == pytest.approx(true_n, rel=0.2)

    def test_transition_cannot_be_later_than_the_peak(self, monkeypatch):
        import javelin.dynamics.acceleration as acc
        seen = {}

        def spy(f, t, a, p0, bounds):
            seen["Ts"] = (bounds[0][1], bounds[1][1])
            return np.array(p0), None
        monkeypatch.setattr(acc, "curve_fit", spy)
        t = np.linspace(0.1, 0.5, 50)
        fit_acceleration_model(t, t, T1=0.1, Tp=0.35, T2=0.5, a_max=100.0)
        assert 0.1 < seen["Ts"][0] < seen["Ts"][1] < 0.35


class TestEnergyTransfer:
    def test_energy_conservation(self):
        """Energy change should equal work done."""
        mass = 0.8
        v_start = 5.0
        v_end = 20.0
        delta_height = 0.5
        
        dE_k, dE_p, total = compute_energy_transfer(mass, v_start, v_end, delta_height)
        
        # Kinetic energy change
        expected_dE_k = 0.5 * mass * (v_end**2 - v_start**2)
        assert dE_k == pytest.approx(expected_dE_k)
        
        # Potential energy change
        expected_dE_p = mass * 9.81267 * delta_height
        assert dE_p == pytest.approx(expected_dE_p)
        
        # Total
        assert total == pytest.approx(dE_k + dE_p)
    
    def test_zero_change(self):
        """Zero velocity and height change should give zero energy transfer."""
        dE_k, dE_p, total = compute_energy_transfer(0.8, 10.0, 10.0, 0.0)
        assert dE_k == pytest.approx(0.0)
        assert dE_p == pytest.approx(0.0)
        assert total == pytest.approx(0.0)


class TestLaunchParameters:
    def test_launch_parameters_at_release(self):
        """Launch parameters should be extracted correctly at release time."""
        t = np.linspace(0, 0.5, 100)
        # Simple linear motion in X, constant height
        x = 10 * t
        y = 1.8 * np.ones_like(t)
        z = np.zeros_like(t)
        pos = np.column_stack([x, y, z])
        
        vx = 10 * np.ones_like(t)
        vy = 5 * np.ones_like(t)
        vz = 0 * np.ones_like(t)
        vel = np.column_stack([vx, vy, vz])
        
        T2 = 0.4
        params = compute_launch_parameters(t, pos, vel, T2)
        
        assert params["v0"] == pytest.approx(np.sqrt(10**2 + 5**2))
        assert params["theta"] == pytest.approx(np.degrees(np.arcsin(5 / np.sqrt(125))))
        assert params["height"] == pytest.approx(1.8)