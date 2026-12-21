"""Aerodynamic coefficients of the discus.

All models use the disc area pi d²/4 and the diameter d.  The angle of attack
is measured between the disc plane and the airflow; the tables cover 0° to 90°
and lift and moment change sign below 0°.  The moment is positive when it
raises the leading edge.

Lift drops suddenly at the stall (about 26° to 32°); the tables keep that.
"""

from math import pi

from pyfly.core.implement import AeroModel, Table

DEFAULT_MODEL = "hubbard2007"

# Hubbard & Cheng (2007), Fig. 2, solid lines; read by eye.  The moment
# follows their measured slope of 0.41 per rad below 25° and -0.11 per rad
# near 90°.
_HUBBARD = {
    "alpha": [0, 10, 20, 26, 30, 35, 40, 50, 60, 70, 80, 90],
    "drag": [.06, .14, .30, .44, .55, .62, .68, .80, .90, 1.0, 1.06, 1.1],
    "lift": [0, .40, .80, 1.02, .86, .62, .58, .50, .43, .35, .20, 0],
    "moment_alpha": [0, 25, 30, 90],
    "moment": [0, .179, .115, 0],
}

_MODELS = {}


def register_model(name, tables, description, source):
    _MODELS[name] = (tables, description, source)


def list_models():
    return {name: entry[1] for name, entry in _MODELS.items()}


def build_model(name, diameter):
    """The model ``name`` for a disc of the given diameter [m]."""
    try:
        tables, _, source = _MODELS[name]
    except KeyError:
        raise KeyError(f"unknown discus model {name!r}, "
                       f"available: {', '.join(_MODELS)}") from None
    return AeroModel(
        name=name, area=pi * diameter**2 / 4.0, length=diameter,
        drag=Table(tables["alpha"], tables["drag"]),
        lift=Table(tables["alpha"], tables["lift"]),
        moment=Table(tables.get("moment_alpha", tables["alpha"]), tables["moment"]),
        angle="plane", valid_deg=(-90.0, 90.0), source=source)


register_model("hubbard2007", _HUBBARD,
               "averaged wind tunnel data and own moment measurement",
               "Hubbard & Cheng (2007), Fig. 2")
