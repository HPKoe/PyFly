"""The fast equations of motion against the vector form, and the flight loop."""

import numpy as np
import pytest

from pyfly.core.environment import Environment
from pyfly.core.equations import compute_state_derivative
from pyfly.core.flight import alpha_history, fly, make_derivative, make_state
from pyfly.implements.javelin import params
from pyfly.implements.javelin.aerodynamics import make_aero_forces_func
from pyfly.implements.javelin.flight import javelin
from pyfly.implements.javelin.javelin_class import Javelin

_RNG = np.random.default_rng(7)


def _random_state():
    axis = _RNG.normal(size=3)
    state = make_state(_RNG.normal(size=3), _RNG.normal(size=3) * 15 + [20, 5, 0],
                       axis, omega_world=_RNG.normal(size=3), spin=_RNG.normal() * 30)
    return state


@pytest.mark.parametrize("wind", [(0.0, 0.0, 0.0), (-4.0, 1.0, 3.0)])
def test_fast_derivative_equals_vector_form(wind):
    implement = javelin(model="gonzalez2019")      # the vector form has no moment curve
    env = Environment(wind=wind)
    fast = make_derivative(implement, env)
    body = Javelin.from_hollow_shell(params.DEFAULT_SHELL, [0, 0, 0], [1, 0, 0], [1, 0, 0])
    aero = make_aero_forces_func(body, env.air_density, params.REFERENCE_AREA,
                                 wind_velocity=wind)
    for _ in range(20):
        state = _random_state()
        slow = compute_state_derivative(0.0, state, implement.mass,
                                        implement.inertia_transverse,
                                        implement.inertia_axial,
                                        gravity=env.gravity, aero_forces_func=aero)
        assert np.allclose(fast(0.0, state), slow, rtol=1e-10, atol=1e-10)


def test_released_below_the_ground_is_a_failed_flight():
    state = make_state([0, -0.1, 0], [20, 10, 0], [1, 0.5, 0])
    res = fly(javelin(), state)
    assert not res["success"] and not res["valid"]
    assert res["reasons"] == ["released at or below the ground"]


def test_adaptive_solver_agrees_with_rk4():
    state = make_state([0, 2, 0], [24.3, 17.6, 0], [0.79, 0.62, 0])
    rk4 = fly(javelin(), state, dt=0.001)
    adaptive = fly(javelin(), state, method="RK45", dt=0.01)
    assert adaptive["distance"] == pytest.approx(rk4["distance"], abs=2e-3)


def test_angle_of_attack_of_a_disc_is_signed():
    # body axis up, flow from the front and slightly from below: +10 deg
    state = make_state([0, 2, 0], [np.cos(np.radians(-10)), np.sin(np.radians(-10)), 0],
                       [0, 1, 0])
    assert alpha_history(state, kind="plane")[0] == pytest.approx(10.0)
    assert alpha_history(state, kind="axis")[0] == pytest.approx(100.0)


def test_moment_with_cp_offset_adds_the_moment_of_the_force():
    """A zero moment curve with a force point behind the COM acts exactly
    like a fixed centre of pressure."""
    from dataclasses import replace
    from pyfly.core import Table
    from pyfly.implements.javelin import javelin
    base = javelin(model="gonzalez2019")
    zero = Table([0.0, 180.0], [0.0, 0.0])
    both = replace(base, aero=replace(base.aero, moment=zero))
    state = make_state([0, 2, 0], [25.0, 12.0, 0.0], [0.9, 0.42, 0.05], spin=3.0)
    f_cp = make_derivative(base, Environment())(0.0, state)
    f_both = make_derivative(both, Environment())(0.0, state)
    assert np.allclose(f_cp, f_both, atol=1e-12)
    assert abs(f_cp[10]) + abs(f_cp[11]) > 1e-3
