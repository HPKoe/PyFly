"""Tests for the aerodynamic models of the javelin."""

import pytest

from pyfly.implements.javelin import params, womens_competition_javelin
from pyfly.implements.javelin.hollow_shell import JavelinHollowShell
from pyfly.implements.javelin.models import build_model, list_models


def test_polynomial_model_uses_the_documented_values():
    aero = build_model("best1995", params.DEFAULT_SHELL)
    for alpha in (0.0, 1.0, 10.0, 95.0):        # no clamp beyond 90 deg
        assert aero.drag(alpha) == params.drag_coefficient_men(alpha)
        assert aero.lift(alpha) == params.lift_coefficient_men(alpha)
    assert aero.cp_offset == params.CP_OFFSET and aero.moment is None


def test_centre_of_pressure_belongs_to_the_given_javelin():
    shell = JavelinHollowShell(womens_competition_javelin())
    aero = build_model("best1995_women", shell)
    assert aero.cp_offset == shell.com_from_tip - shell.length / 2


@pytest.mark.parametrize("name", list_models())
def test_every_listed_model_can_be_built(name):
    aero = build_model(name, params.DEFAULT_SHELL)
    assert aero.drag(5.0) > 0 and aero.lift(5.0) > 0 and aero.source


def test_unknown_model():
    with pytest.raises(KeyError, match="nope"):
        build_model("nope", params.DEFAULT_SHELL)


def test_reference_area_scales_with_the_planform():
    women = JavelinHollowShell(womens_competition_javelin())
    men = build_model("best1995", params.DEFAULT_SHELL)
    assert men.area == pytest.approx(params.REFERENCE_AREA, rel=1e-12)
    ratio = women.planform_area / params.DEFAULT_SHELL.planform_area
    assert build_model("best1995_women", women).area == pytest.approx(
        params.REFERENCE_AREA * ratio, rel=1e-12)
    assert 0.7 < ratio < 0.8
