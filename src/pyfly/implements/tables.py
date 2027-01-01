"""Digitised coefficient tables shipped with the package.

Every file in ``implements/<name>/data`` starts with ``#`` lines that name the
figure it was read from, the definitions and the reading error.
"""

from pathlib import Path

import pandas as pd

from pyfly.core.implement import Table


def load(implement, name):
    """The table ``name`` (without .csv) of an implement as a DataFrame."""
    path = Path(__file__).parent / implement / "data" / f"{name}.csv"
    return pd.read_csv(path, comment="#")


def column(frame, name, scale=1.0, mirror=False):
    """A :class:`Table` of one column against ``alpha_deg``; gaps are dropped.

    ``mirror=True`` adds negative angles with the sign of the value reversed,
    for coefficients that change sign with the angle.
    """
    rows = frame[["alpha_deg", name]].dropna()
    alpha, values = list(rows["alpha_deg"]), [scale * v for v in rows[name]]
    if mirror:
        alpha = [-a for a in alpha[:0:-1]] + alpha
        values = [-v for v in values[:0:-1]] + values
    return Table(alpha, values)
