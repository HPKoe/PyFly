"""Lift and gyroscopic term against motions with a known solution.

These two terms used to be covered only by recorded throws.
"""

import numpy as np
import pytest
from scipy.spatial.transform import Rotation as R

from pyfly.core.equations import compute_state_derivative
from pyfly.implements.javelin.flight import simulate_release
from pyfly.core.integrator import rk4_step
from pyfly.implements.javelin import params


def test_lift_bends_the_path_into_a_circle():
    """Without gravity, constant lift gives a circle of radius 2m / (rho A CL)."""
    cl = 0.2
    res = simulate_release(30.0, 0.0, 10.0, release_height=100.0, gravity=0.0,
                           drag_coeff_func=lambda a: 0.0,
                           lift_coeff_func=lambda a: cl,
                           ground_reference="none", dt=0.001, t_max=0.1)
    radius = 2 * params.MASS / (params.RHO_AIR * params.REFERENCE_AREA * cl)
    v = res["y"][-1, 3:6]
    turned = np.arctan2(v[1], v[0])
    assert np.linalg.norm(v) == pytest.approx(30.0, rel=1e-9)   # lift does no work
    assert turned == pytest.approx(30.0 * 0.1 / radius, rel=1e-6)


def test_spinning_body_precesses_under_a_torque():
    """A moment turns the axis of a fast top at the rate M / (I_axial * spin)."""
    I_t, I_a, spin, torque = 0.02, 0.03, 300.0, 0.5
    rate = torque / (I_a * spin)

    def gravity_like_torque(state):
        # constant size, always about the horizontal axis across the body axis
        z = R.from_quat(state[6:10]).as_matrix()[:, 2]
        axis = np.cross([0.0, 1.0, 0.0], z)
        world = torque * axis / np.linalg.norm(axis)
        return np.zeros(3), R.from_quat(state[6:10]).inv().apply(world)

    state = np.zeros(13)
    state[6:10] = [0.0, 0.0, 0.0, 1.0]              # axis along +Z, horizontal
    state[10:13] = [0.0, rate, spin]                # steady precession about Y
    f = lambda t, y: compute_state_derivative(
        t, y, 1.0, I_t, I_a, gravity=0.0, aero_forces_func=gravity_like_torque)
    for _ in range(4000):
        state = rk4_step(f, 0.0, state, 2.5e-4)
    z = R.from_quat(state[6:10]).as_matrix()[:, 2]
    assert z[1] == pytest.approx(0.0, abs=1e-6)     # no nutation
    assert np.arctan2(z[0], z[2]) == pytest.approx(rate * 1.0, rel=1e-5)
