"""Wind-tunnel models of Best, Bartlett & Sawyer (1995), Table 2."""

import math

import pytest

from pyfly.implements.javelin import params, simulate_release, womens_competition_javelin
from pyfly.implements.javelin.hollow_shell import JavelinHollowShell
from pyfly.implements.javelin.models import BEST1995_JAVELINS, build_model, list_models

WOMEN = JavelinHollowShell(womens_competition_javelin())
RHO = 1.225


def _shell(name):
    return WOMEN if name in ("a91", "a90") else params.DEFAULT_SHELL


def _cp_distance(aero, alpha):
    """H = M / N [m], negative when the centre of pressure lies behind the COM."""
    r = math.radians(alpha)
    normal = aero.lift(alpha) * math.cos(r) + aero.drag(alpha) * math.sin(r)
    return aero.moment(alpha) * aero.length / normal


def test_the_old_rules_mens_javelin_is_left_out():
    names = set(list_models())
    assert {f"best1995_{j}" for j in BEST1995_JAVELINS} <= names
    assert "best1995_a85" not in names and "best1995" not in names


def test_coefficients_reproduce_table_2():
    """A86 at 30 deg: K_L = 8.001e-6*900 + 79.38e-6*30, K_D, K_M as printed."""
    aero = build_model("best1995_a86", params.DEFAULT_SHELL)
    k_l = 8.001e-6 * 900 + 79.38e-6 * 30
    k_d = 8.148e-6 * 900 - 6.910e-5 * 30 + 8.878e-4
    k_m = 21.45e-7 * 900 - 12.63e-6 * 30
    assert aero.lift(30.0) == pytest.approx(2 * k_l / RHO)
    assert aero.drag(30.0) == pytest.approx(2 * k_d / RHO)
    assert aero.moment(30.0) == pytest.approx(-2 * k_m / RHO)    # nose-down
    assert aero.lift(0.0) == 0.0 and aero.moment(0.0) == 0.0
    assert aero.area == pytest.approx(1.0) and abs(aero.cp_offset) < 1e-12


@pytest.mark.parametrize("name, h30", [("a86", -0.136), ("n86", -0.076),
                                       ("a91", -0.041), ("a90", -0.053)])
def test_centre_of_pressure_matches_figure_7(name, h30):
    """Best et al. (1995), Fig. 7: CP behind the COM at 30 deg."""
    aero = build_model(f"best1995_{name}", _shell(name))
    assert _cp_distance(aero, 30.0) == pytest.approx(h30, abs=0.005)


@pytest.mark.parametrize("name, crossing", [("a86", 5.9), ("n86", 10.5),
                                            ("a91", 7.4), ("a90", 5.2)])
def test_moment_is_nose_up_below_the_zero_crossing(name, crossing):
    aero = build_model(f"best1995_{name}", _shell(name))
    assert aero.moment(crossing - 1.5) > 0.0 > aero.moment(crossing + 1.5)


def test_valid_ranges_follow_the_wind_tunnel():
    assert build_model("best1995_a86", params.DEFAULT_SHELL).valid_deg == (0.0, 33.0)
    assert build_model("best1995_a91", WOMEN).valid_deg == (0.0, 43.0)


def test_women_models_refer_to_the_womens_shell():
    """On the women's shell the measured data are used unchanged."""
    aero = build_model("best1995_a91", WOMEN)
    assert aero.area == pytest.approx(1.0) and aero.length == pytest.approx(1.0)
    assert abs(aero.cp_offset) < 1e-12


def test_a86_flies_like_the_paper():
    """Near the fixed-speed optimum at 30 m/s (test calculation, 91.1 m);
    Best et al. give about 89 m with the speed falling with angle."""
    res = simulate_release(30.0, 40.2, -8.6, model="best1995_a86", dt=0.002)
    assert not res["out_of_validity"]
    assert 89.0 < res["tip_distance"] < 93.0
