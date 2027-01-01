"""Aerodynamic coefficients of the discus.

All models use the disc area pi d²/4 and the diameter d.  The angle of attack
is measured between the disc plane and the airflow; the tables cover 0° to 90°
and lift and moment change sign below 0°.  The moment is positive when it
raises the leading edge.

Lift drops suddenly at the stall (about 26° to 32°); the tables keep that.
"""

from math import pi

from pyfly.core.implement import AeroModel
from pyfly.implements.tables import column, load

DEFAULT_MODEL = "hubbard2007"

_MODELS = {}


def register_model(name, file, columns, description, source):
    """``columns``: names of the drag, lift and moment columns in ``file``."""
    _MODELS[name] = (file, columns, description, source)


def list_models():
    return {name: entry[2] for name, entry in _MODELS.items()}


def build_model(name, diameter):
    """The model ``name`` for a disc of the given diameter [m]."""
    try:
        file, (cd, cl, cm), _, source = _MODELS[name]
    except KeyError:
        raise KeyError(f"unknown discus model {name!r}, "
                       f"available: {', '.join(_MODELS)}") from None
    frame = load("discus", file)
    return AeroModel(
        name=name, area=pi * diameter**2 / 4.0, length=diameter,
        drag=column(frame, cd), lift=column(frame, cl), moment=column(frame, cm),
        angle="plane", valid_deg=(-90.0, 90.0), source=source)


register_model("hubbard2007", "hubbard_cheng2007_discus", ("CD", "CL", "CM"),
               "averaged wind tunnel data and own moment measurement",
               "Hubbard & Cheng (2007), Fig. 2, solid lines")
register_model("seo2015", "seo2015_womens_discus", ("CD_20ms", "CL_20ms", "CM_20ms"),
               "women's discus spinning at 7 rev/s, 20 m/s",
               "Seo et al. (2015), Fig. 1")
