"""28-athlete validation of the corrected 6-DOF flight model.

Each measured release is re-simulated with the corrected physics and checked
against physical sanity bounds.  Validation runs at the **measured** release
speeds (v0 ~ 21-27 m/s), not at the 30 m/s reference of the article's
parametric analyses (design decision 6).

Angle convention:
    ``process_csv`` reports ``axis_elevation`` = gamma, the javelin's angle
    above the horizontal (mean 36.8 deg over the dataset).  The angle of
    attack is alpha = gamma - theta (mean 2.45 deg).

Coherence: lift, drag and the pitch rate at release move the tip range away
from the parabolic range by less than 2 m, except for JN_03 and MV_01 (nose
rising fast or pointing far to the side at release).
"""

from pathlib import Path

import numpy as np
import pandas as pd

from javelin.data.processor import process_csv, simulate_launch
from javelin.dynamics.flight import validate_flight


def simulate_athlete(label, launch, shell=None):
    """Re-simulate one measured release with the corrected model.

    Parameters
    ----------
    label : str — athlete/throw identifier.
    launch : dict — output of ``process_csv`` (keys ``v0``, ``theta``,
        ``axis_elevation``, ``axis_yaw``, ``release_height``, ``pitch_rate``, ``range_simple``).
    shell : JavelinHollowShell, optional — defaults to the men's competition
        javelin (``params``-based default inside ``simulate_release``).

    Returns
    -------
    dict with keys ``label``, ``v0``, ``theta_deg``, ``gamma_deg``,
    ``alpha_deg``, ``yaw_deg``, ``release_height``, ``pitch_rate`` [rad/s], ``range_projectile``,
    ``range_tip``, ``range_com``, ``alpha_max_deg``, ``valid``, ``reasons``.
    """
    theta = float(launch["theta"])
    gamma = float(launch["axis_elevation"])
    alpha = gamma - theta
    v0 = float(launch["v0"])
    height = float(launch["release_height"])
    pitch_rate = float(launch["pitch_rate"])

    res = simulate_launch(launch, shell=shell)
    valid, reasons = validate_flight(res)

    tip = res.get("tip_distance")
    com = res.get("range_com_x")
    amax = res.get("alpha_max_deg")

    return {
        "label": label,
        "v0": v0,
        "theta_deg": theta,
        "gamma_deg": gamma,
        "alpha_deg": alpha,
        "yaw_deg": float(launch["axis_yaw"]),
        "release_height": height,
        "pitch_rate": pitch_rate,
        "range_projectile": float(launch["range_simple"]),
        "range_tip": float(tip) if tip is not None else np.nan,
        "range_com": float(com) if com is not None else np.nan,
        "alpha_max_deg": float(amax) if amax is not None else np.nan,
        "valid": bool(valid),
        "reasons": "; ".join(reasons),
    }


def run_validation(data_dir="DataCSV", shell=None):
    """Process every athlete CSV in ``data_dir`` and re-simulate it.

    Returns
    -------
    pd.DataFrame — one row per athlete/throw (28 rows for the standard
    dataset), as produced by :func:`simulate_athlete`.
    """
    files = sorted(Path(data_dir).glob("*.csv"))
    if not files:
        raise FileNotFoundError(f"no athlete CSV files found in {data_dir!r}")

    rows = []
    for path in files:
        launch = process_csv(path, use_6dof_range=False)
        rows.append(simulate_athlete(launch["label"], launch, shell=shell))
    return pd.DataFrame(rows)
