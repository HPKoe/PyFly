"""CFD moment of Gonzalez-Martinez et al. (2019, Fig. 13) as model gonzalez2019_cfd."""

import pytest

from pyfly.implements.javelin import params
from pyfly.implements.javelin.models import build_model, gonzalez2019_moment_K
from pyfly.implements.tables import load


def test_fit_per_angle_goes_through_the_fast_runs():
    alpha, k = gonzalez2019_moment_K()
    assert alpha == [0.0, 8.0, 16.0, 45.0] and k[0] == 0.0
    pts = load("javelin", "gonzalez2019_cfd_moment_Nm")
    at45 = pts[(pts["alpha_deg"] == 45) & (pts["v_mps"] == 30)]["M_Nm"].iloc[0]
    assert k[3] * 900 == pytest.approx(at45, rel=0.1)
    assert all(v < 0 for v in k[1:])          # nose-down above 15 m/s, as the paper says


def test_reference_javelin_reproduces_the_dimensional_moment():
    aero = build_model("gonzalez2019_cfd", params.DEFAULT_SHELL)
    _, k = gonzalez2019_moment_K()
    q_per_v2 = 0.5 * 1.225
    assert aero.moment(45.0) * aero.area * aero.length * q_per_v2 == pytest.approx(k[3])
    assert aero.cp_offset == pytest.approx(0.0, abs=1e-12)


def test_forces_are_those_of_gonzalez2019():
    a, b = build_model("gonzalez2019_cfd", params.DEFAULT_SHELL), build_model("gonzalez2019", params.DEFAULT_SHELL)
    assert a.drag(20.0) == b.drag(20.0) and a.lift(20.0) == b.lift(20.0) and b.moment is None


def test_cfd_moment_is_much_weaker_than_the_wind_tunnel():
    shell = params.DEFAULT_SHELL
    cfd, best = build_model("gonzalez2019_cfd", shell), build_model("best1995_a86", shell)
    m = lambda aero: aero.moment(30.0) * aero.area * aero.length
    assert 0.0 < m(cfd) / m(best) < 0.2
