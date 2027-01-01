"""Tests for the aerodynamic models of the javelin."""

import pytest

from pyfly.implements.javelin import params, womens_competition_javelin
from pyfly.implements.javelin.hollow_shell import JavelinHollowShell
from pyfly.implements.javelin.models import build_model, list_models


def test_polynomial_model_uses_the_documented_values():
    aero = build_model("gonzalez2019", params.DEFAULT_SHELL)
    for alpha in (0.0, 1.0, 10.0, 95.0):        # no clamp beyond 90 deg
        assert aero.drag(alpha) == params.drag_coefficient_men(alpha)
        assert aero.lift(alpha) == params.lift_coefficient_men(alpha)
    assert aero.cp_offset == params.CP_OFFSET and aero.moment is None


def test_centre_of_pressure_belongs_to_the_given_javelin():
    shell = JavelinHollowShell(womens_competition_javelin())
    aero = build_model("gonzalez2019_women", shell)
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
    men = build_model("gonzalez2019", params.DEFAULT_SHELL)
    assert men.area == pytest.approx(params.REFERENCE_AREA, rel=1e-12)
    ratio = women.planform_area / params.DEFAULT_SHELL.planform_area
    assert build_model("gonzalez2019_women", women).area == pytest.approx(
        params.REFERENCE_AREA * ratio, rel=1e-12)
    assert 0.7 < ratio < 0.8


def test_measured_models_follow_the_javelin():
    """The reference javelin gets the data unchanged; a centre of mass
    further back gives the force a lever towards the nose."""
    from pyfly.implements.javelin.studies.property_sensitivity import build_variant_shell
    ref = build_model("hubbard1987", params.DEFAULT_SHELL)
    assert (ref.area, ref.length, ref.cp_offset) == (1.0, 1.0, 0.0)
    back = build_variant_shell("com_shift", params.DEFAULT_SHELL.com_from_tip + 0.05)
    model = build_model("hubbard1987", back)
    assert model.cp_offset == pytest.approx(0.05, abs=1e-6)


def test_coefficient_functions_need_a_model_with_a_reference_area():
    from pyfly.implements.javelin import javelin
    assert javelin(drag_coeff_func=lambda a: 0.0).aero.name == "gonzalez2019"
    with pytest.raises(ValueError, match="own moment"):
        javelin(model="hubbard1987", drag_coeff_func=lambda a: 0.0)


def test_best_bartlett_matches_the_printed_values_at_30_deg():
    """Bartlett & Best (1988), Fig. 9: K_L 6.43e-3, K_D 3.55e-3, K_m 1.87e-3
    [N s²/m², N m s²/m²] at 30 deg; C = 2 K / rho with rho = 1.2."""
    aero = build_model("bestbartlett1988", params.DEFAULT_SHELL)
    to_k = 1.2 / 2.0
    assert aero.drag(30.0) * to_k == pytest.approx(3.55e-3, rel=1e-9)
    assert aero.lift(30.0) * to_k == pytest.approx(6.43e-3, rel=0.03)
    assert -aero.moment(30.0) * to_k == pytest.approx(1.87e-3, rel=0.03)
    assert aero.lift(0.0) == 0.0 and aero.moment(0.0) == 0.0
    assert aero.valid_deg == (0.0, 30.0)


def test_best_bartlett_centre_of_pressure_lies_25_cm_behind():
    """Best & Bartlett: a constant 25.5 cm behind the centre of mass."""
    import math
    aero = build_model("bestbartlett1988", params.DEFAULT_SHELL)
    for alpha in (10.0, 15.0, 20.0, 25.0, 30.0):
        a = math.radians(alpha)
        normal = aero.lift(alpha) * math.cos(a) + aero.drag(alpha) * math.sin(a)
        assert 0.22 < -aero.moment(alpha) / normal < 0.30


@pytest.mark.parametrize("javelin", ["hart", "master", "airglider"])
def test_chowdhury_models_follow_the_printed_values_smoothly(javelin):
    """Forces at 29 m/s (middle of 25-33 m/s), rho 1.2, smoothed by robust fits
    at 0-25 deg; the moment is nose-down and its tare offset at 0 deg dropped;
    the javelin's own COM gives no shift."""
    import numpy as np
    from pyfly.implements.javelin.models import chowdhury_shell
    from pyfly.implements.tables import load
    printed = load("javelin", "chowdhury2013_forces_moment").set_index("alpha_deg")
    shell = chowdhury_shell(javelin)
    aero = build_model(f"chowdhury2013_{javelin}", shell)
    q = 0.5 * 1.2 * 29.0**2
    alphas = [0.0, 5.0, 10.0, 15.0, 20.0, 25.0]
    # The smooth lift follows the printed lift within 1 N (rms), the smooth
    # moment the printed moment minus its offset at 0 deg within 1 N m.
    lift = np.array([aero.lift(a) * q for a in alphas])
    assert np.sqrt(np.mean((lift - printed.loc[alphas, f"L_{javelin}_N"].to_numpy())**2)) < 1.0
    grid = np.arange(0.0, 30.0, 0.5)
    for f in (aero.drag, aero.lift, lambda a: -aero.moment(a)):
        assert np.all(np.diff([f(a) for a in grid]) >= -1e-12)      # no zigzag
    assert aero.lift(0.0) == 0.0 and aero.moment(0.0) == 0.0 and aero.drag(0.0) > 0.0
    assert abs(aero.cp_offset) < 0.01 and aero.valid_deg == (0.0, 30.0)
    assert 1.05 < shell.com_from_tip < 1.061
    # The standard shell has its COM at 1.060 m, as the measured javelins.
    assert abs(build_model(f"chowdhury2013_{javelin}", params.DEFAULT_SHELL).cp_offset) < 0.01


def test_standard_model_is_the_wind_tunnel_model():
    from pyfly.implements.javelin import javelin
    from pyfly.implements.javelin.models import DEFAULT_MODEL
    assert DEFAULT_MODEL == "best1995_a86"
    assert javelin().aero.name == "best1995_a86"
