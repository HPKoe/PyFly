"""
Unit tests for numerical integrators.
"""

import pytest
import numpy as np
from javelin.dynamics.integrator import (
    rk4_step, integrate_rk4, integrate_adaptive, ground_impact_event,
    simulate_flight,
)


class TestRK4Step:
    def test_constant_derivative(self):
        """RK4 should be exact for constant derivative."""
        f = lambda t, y: np.array([1.0])  # dy/dt = 1
        y0 = np.array([0.0])
        dt = 0.1
        y_new = rk4_step(f, 0.0, y0, dt)
        assert y_new == pytest.approx([0.1])
    
    def test_linear_function(self):
        """RK4 should be exact for linear function."""
        f = lambda t, y: np.array([2.0 * t])  # dy/dt = 2t → y = t²
        y0 = np.array([0.0])
        dt = 0.1
        y_new = rk4_step(f, 0.0, y0, dt)
        # Analytical: y(0.1) = 0.1² = 0.01
        assert y_new == pytest.approx([0.01], abs=1e-6)


class TestIntegrateRK4:
    def test_constant_velocity(self):
        """Constant velocity should give linear position."""
        f = lambda t, y: np.array([10.0, 0.0, 0.0])  # constant velocity
        y0 = np.array([0.0, 0.0, 0.0])
        t_span = (0.0, 1.0)
        dt = 0.1
        
        t, y = integrate_rk4(f, t_span, y0, dt)
        # Final position should be 10 m
        assert y[-1, 0] == pytest.approx(10.0, abs=1e-6)
    
    def test_free_fall(self):
        """Free fall should match analytical solution."""
        g = 9.81
        f = lambda t, y: np.array([y[1], -g])  # dy/dt = v, dv/dt = -g
        y0 = np.array([0.0, 10.0])  # initial height 0, velocity 10 m/s up
        t_span = (0.0, 2.0)
        dt = 0.01
        
        t, y = integrate_rk4(f, t_span, y0, dt)
        # Analytical: y(t) = 10*t - 0.5*g*t²
        y_analytical = 10.0 * t - 0.5 * g * t**2
        assert np.allclose(y[:, 0], y_analytical, atol=1e-4)


class TestAdaptiveIntegrator:
    def test_vs_rk4(self):
        """Adaptive integrator should match RK4 for simple problem."""
        f = lambda t, y: np.array([y[1], -9.81])
        y0 = np.array([0.0, 10.0])
        t_span = (0.0, 1.0)
        
        # RK4
        t_rk4, y_rk4 = integrate_rk4(f, t_span, y0, 0.01)
        
        # Adaptive
        result = integrate_adaptive(f, t_span, y0, method="RK45", rtol=1e-8, atol=1e-10)
        t_adapt = result.t
        y_adapt = result.y.T
        
        # Interpolate RK4 to adaptive time points
        y_rk4_interp = np.array([np.interp(t_adapt, t_rk4, y_rk4[:, i]) for i in range(2)]).T
        assert np.allclose(y_adapt, y_rk4_interp, atol=1e-4)


class TestGroundImpactEvent:
    def test_ground_level(self):
        """Event should be zero at ground level."""
        y = np.array([0.0, 0.0, 0.0])  # y=0
        assert ground_impact_event(0.0, y) == 0.0
    
    def test_above_ground(self):
        """Event should be positive above ground."""
        y = np.array([0.0, 1.0, 0.0])  # y=1
        assert ground_impact_event(0.0, y) > 0
    
    def test_event_attributes(self):
        """Event should be terminal and detect decreasing direction."""
        assert ground_impact_event.terminal is True
        assert ground_impact_event.direction == -1


class TestSimulateFlight:
    def test_simple_trajectory(self):
        """Simple projectile should have positive range."""
        def simple_rhs(t, y):
            # No aerodynamics, just gravity
            return np.array([y[3], y[4], y[5], 0.0, -9.81, 0.0,
                            0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        
        y0 = np.zeros(13)
        y0[0:3] = [0.0, 1.8, 0.0]  # release height
        y0[3:6] = [20.0, 10.0, 0.0]  # velocity
        
        result = simulate_flight(simple_rhs, y0, dt=0.01, t_max=5.0, method="rk4")
        assert result["success"]
        assert result["range"] > 0
        assert result["impact_state"][1] == pytest.approx(0.0, abs=0.1)  # near ground
    
    def test_adaptive_method(self):
        """Adaptive method should also work."""
        def simple_rhs(t, y):
            return np.array([y[3], y[4], y[5], 0.0, -9.81, 0.0,
                            0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        
        y0 = np.zeros(13)
        y0[0:3] = [0.0, 1.8, 0.0]
        y0[3:6] = [20.0, 10.0, 0.0]
        
        result = simulate_flight(simple_rhs, y0, t_max=5.0, method="RK45")
        assert result["success"]
        assert result["range"] > 0

def _ballistic(t, y):
    dy = np.zeros(13)
    dy[0:3] = y[3:6]
    dy[4] = -9.81
    return dy


def _ballistic_start():
    y0 = np.zeros(13)
    y0[0:5] = [0.0, 1.8, 0.0, 20.0, 10.0]
    return y0


class TestFlightEnd:
    @pytest.mark.parametrize("method", ["rk4", "RK45"])
    def test_time_limit_in_the_air_is_not_a_landing(self, method):
        res = simulate_flight(_ballistic, _ballistic_start(), dt=0.01, t_max=1.0,
                              method=method)
        assert not res["success"]
        assert res["range"] is None and res["impact_state"] is None
        assert res["failure_reason"] == "no ground impact detected"

    def test_caller_event_is_not_a_landing(self):
        def apex(t, y):
            return y[4]
        apex.terminal = True
        res = simulate_flight(_ballistic, _ballistic_start(), method="RK45",
                              events=[apex])
        assert res["t"][-1] == pytest.approx(10.0 / 9.81, abs=1e-6)
        assert not res["success"] and res["range"] is None

    def test_rk4_rejects_events_it_cannot_handle(self):
        with pytest.raises(ValueError, match="events"):
            simulate_flight(_ballistic, _ballistic_start(), events=[lambda t, y: 1.0])

    def test_numerical_breakdown_is_named(self):
        def breaks(t, y):
            return _ballistic(t, y) if t < 0.5 else np.full(13, np.nan)
        res = simulate_flight(breaks, _ballistic_start(), dt=0.01, t_max=5.0)
        assert not res["success"]
        assert res["failure_reason"] == "invalid state (NaN/inf)"
