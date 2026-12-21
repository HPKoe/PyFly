"""Aerodynamic models of the javelin.

``build_model(name, shell)`` returns an :class:`~pyfly.core.implement.AeroModel`
for one javelin; ``list_models()`` describes the available ones.  Coefficients,
reference area and reference length of a model belong together and must not be
mixed.
"""

from pyfly.core.implement import AeroModel
from pyfly.implements.javelin import params

DEFAULT_MODEL = "best1995"
_MODELS = {}


def register_model(name, build, description):
    """Add a model.  ``build(shell) -> AeroModel``."""
    _MODELS[name] = (build, description)


def list_models():
    """Names and descriptions of all models."""
    return {name: description for name, (_, description) in _MODELS.items()}


def build_model(name, shell):
    """The aerodynamic model ``name`` for the javelin ``shell``."""
    try:
        build, _ = _MODELS[name]
    except KeyError:
        raise KeyError(f"unknown aerodynamic model {name!r}, "
                       f"available: {', '.join(_MODELS)}") from None
    return build(shell)


def _polynomial(name, drag, lift):
    def build(shell):
        return AeroModel(
            name=name, area=params.REFERENCE_AREA, length=shell.length,
            drag=drag, lift=lift,
            cp_offset=shell.com_from_tip - shell.length / 2.0,
            valid_deg=(params.ALPHA_VALIDITY_MIN, params.ALPHA_VALIDITY_MAX),
            source="Best et al. (1995)")
    return build


register_model(
    "best1995",
    _polynomial("best1995", params.drag_coefficient_men, params.lift_coefficient_men),
    "polynomials for the men's javelin attributed to Best et al. (1995), "
    "fixed centre of pressure at half the length")
register_model(
    "best1995_women",
    _polynomial("best1995_women", params.drag_coefficient_women,
                params.lift_coefficient_women),
    "polynomials for the women's javelin, fixed centre of pressure at half "
    "the length")
