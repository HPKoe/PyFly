"""Tests for the registry of aerodynamic models."""

import pytest

from javelin.physics import params
from javelin.physics.aerodynamic_models import get_model, list_models


def test_best1995_is_the_simulated_model():
    model = get_model("best1995")
    for alpha in (0.0, 1.0, 10.0, 95.0):        # no clamp beyond 90 deg
        assert model["cd"](alpha) == params.drag_coefficient_men(alpha)
        assert model["cl"](alpha) == params.lift_coefficient_men(alpha)
    assert model["cp"](5.0, 0.8, 2.3) == pytest.approx(-0.35)   # any javelin
    assert model["cp"](0.0, params.COM_FROM_TIP, params.LENGTH) == params.CP_OFFSET


@pytest.mark.parametrize("name", ["gonzalez2019", "seo2023"])
def test_unfinished_models_do_not_return_other_data(name):
    assert name in list_models()
    with pytest.raises(NotImplementedError, match=name):
        get_model(name)


def test_unknown_model():
    with pytest.raises(KeyError):
        get_model("nope")
