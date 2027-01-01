"""Physical checks that every implement has to pass."""

import numpy as np
import pytest

from pyfly.core.environment import Environment
from pyfly.core.flight import body_axis, fly, make_state
from pyfly.implements.ball import hammer, shot_put
from pyfly.implements.discus import discus
from pyfly.implements.javelin.flight import javelin

IMPLEMENTS = {
    "javelin": javelin,
    "discus men": lambda: discus("men"),
    "discus women": lambda: discus("women"),
    "shot put": shot_put,
    "hammer": hammer,
}
VACUUM = Environment(air_density=0.0, gravity=9.81)


def _release(make, spin=0.0, speed=20.0, angle=40.0):
    a = np.radians(angle)
    axis = [np.cos(a), np.sin(a), 0.0] if make is javelin else [0.1, 1.0, 0.2]
    return make_state([0.0, 2.5, 0.0], [speed * np.cos(a), speed * np.sin(a), 0.0],
                      axis, omega_world=[0.3, -0.2, 0.4], spin=spin)


@pytest.mark.parametrize("name", IMPLEMENTS)
def test_vacuum_flight_is_a_parabola(name):
    make = IMPLEMENTS[name]
    res = fly(make(), _release(make), VACUUM, dt=0.002, detect_landing=False, t_max=2.0)
    t = res["t"]
    expected = 2.5 + 20 * np.sin(np.radians(40)) * t - 0.5 * 9.81 * t**2
    assert np.allclose(res["y"][:, 1], expected, atol=1e-9)


@pytest.mark.parametrize("name", IMPLEMENTS)
def test_energy_is_conserved_without_air(name):
    make = IMPLEMENTS[name]
    body = make()
    res = fly(body, _release(make, spin=30.0), VACUUM, dt=0.002,
              detect_landing=False, t_max=2.0)
    y = res["y"]
    q = y[:, 6:10]
    assert np.allclose(np.linalg.norm(q, axis=1), 1.0, atol=1e-6)
    w = y[:, 10:13]
    rot = 0.5 * (body.inertia_transverse * (w[:, 0]**2 + w[:, 1]**2)
                 + body.inertia_axial * w[:, 2]**2)
    move = 0.5 * body.mass * np.sum(y[:, 3:6]**2, axis=1) + body.mass * 9.81 * y[:, 1]
    assert np.ptp(rot + move) < 1e-8 * (rot + move)[0]


@pytest.mark.parametrize("name", IMPLEMENTS)
def test_spin_axis_stays_fixed_without_a_moment(name):
    make = IMPLEMENTS[name]
    state = _release(make, spin=40.0)
    state[10:12] = 0.0                       # pure spin about the symmetry axis
    res = fly(make(), state, VACUUM, dt=0.002, detect_landing=False, t_max=2.0)
    axes = body_axis(res["y"])
    assert np.allclose(axes, axes[0], atol=1e-9)


@pytest.mark.parametrize("name", IMPLEMENTS)
def test_distance_converges_with_the_time_step(name):
    make = IMPLEMENTS[name]
    coarse, fine = (fly(make(), _release(make, speed=25.0), dt=dt)["distance"]
                    for dt in (0.004, 0.001))
    assert coarse == pytest.approx(fine, abs=2e-3)
