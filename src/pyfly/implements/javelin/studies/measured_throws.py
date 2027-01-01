"""Regression test against measured throws.

Every throw of ``data/measured_throws.csv`` is simulated with its measured
release speed, release angle, angle of attack, release height and (where
printed) angle of yaw; the pitch rate is 0, the air still.  The simulated
range is measured from the release point, the official distance from the
foul line, so the javelin's distance behind the foul line at release, d(0),
is subtracted:  predicted = range - d(0).  Where d(0) or the release height
is not printed, the mean of the printed values of the same sex is used and
marked (``d0_assumed``, ``height_assumed``): d(0) 2.20 m for men (Best et al.
1995), 2.60 m for women (Lehmann 2010); height 1.92 m for men (all printed
men's heights) and 1.67 m for women (Best et al.
1993).

Best et al. (1995) accept their simulation because it agrees with the three
throws of thrower M1 within +-2.5 m (``TOLERANCE_BEST``).  For the other
throws the javelin type is unknown, so they only test the spread.

The World Championship throws (1995, 1999, 2007, 2009; sources ``morriss1997``,
``campos2004``, ``tauchi2007``, ``lehmann2010``) are the best throws of elite
finalists with modern javelins of unknown make, measured at 50-100 Hz; wind,
pitch rate and (mostly) d(0) are unknown.  They test the models against
competition throws, not against a known javelin.
"""

import numpy as np
import pandas as pd

from pyfly.implements.javelin.flight import simulate_release
from pyfly.implements.javelin.hollow_shell import JavelinHollowShell
from pyfly.implements.javelin.segments import womens_competition_javelin
from pyfly.implements.tables import load

DT = 0.002
TOLERANCE_BEST = 2.5          # [m], Best et al. (1995)
MODELS = {"men": ("best1995_a86", "best1995_n86", "bestbartlett1988", "meta", "hubbard1987",
                   "gonzalez2019", "gonzalez2019_cfd"),
          "women": ("best1995_a91", "best1995_a90")}


def throws():
    """The measured throws, with d(0) filled in where it is not printed."""
    df = load("javelin", "measured_throws")
    for col in ("d0", "height"):
        df[f"{col}_assumed"] = df[col].isna()
        df[col] = df[col].fillna(df.groupby("sex")[col].transform("mean"))
    return df


def _shell(sex):
    return None if sex == "men" else JavelinHollowShell(womens_competition_javelin())


def simulate(throw, model, with_yaw=True):
    """One measured throw with one model; returns a result row."""
    yaw = throw["yaw"] if with_yaw and np.isfinite(throw["yaw"]) else 0.0
    r = simulate_release(throw["v"], throw["theta"], throw["alpha"],
                         release_height=throw["height"], model=model, dt=DT,
                         shell=_shell(throw["sex"]), sideslip_deg=yaw)
    predicted = r["tip_distance"] - throw["d0"]
    return {"throw": throw["throw"], "sex": throw["sex"], "source": throw["source"],
            "model": model, "with_yaw": bool(with_yaw), "yaw_deg": yaw, "distance_m": throw["distance_m"],
            "range_m": r["tip_distance"], "d0_m": throw["d0"],
            "d0_assumed": bool(throw["d0_assumed"]),
            "height_assumed": bool(throw["height_assumed"]), "predicted_m": predicted,
            "error_m": predicted - throw["distance_m"],
            "error_pct": 100.0 * (predicted - throw["distance_m"]) / throw["distance_m"],
            "sim_source_m": throw["sim_source_m"], "alpha_max_deg": r["alpha_max_deg"],
            "valid": not r["out_of_validity"]}


def _cases():
    for _, throw in throws().iterrows():
        for model in MODELS[throw["sex"]]:
            yield throw, model, True
            if np.isfinite(throw["yaw"]):
                yield throw, model, False


def _run_case(case):
    return simulate(*case)


def run(map=map):
    """All throws with all models (and, where a yaw angle is printed, also without it)."""
    return pd.DataFrame(list(map(_run_case, list(_cases()))))


def summary(results):
    """Mean error, mean absolute error and largest absolute error per model
    and group of throws (with the yaw angle where it is printed)."""
    df = results[results["with_yaw"]]
    rows = []
    for (source, model), g in df.groupby(["source", "model"], sort=False):
        rows.append({"source": source, "model": model, "n": len(g),
                     "mean_error_m": g["error_m"].mean(),
                     "sd_error_m": g["error_m"].std(),
                     "mean_abs_error_m": g["error_m"].abs().mean(),
                     "max_abs_error_m": g["error_m"].abs().max(),
                     "mean_abs_error_pct": g["error_pct"].abs().mean(),
                     "within_best_tolerance": bool((g["error_m"].abs() <= TOLERANCE_BEST).all())})
    return pd.DataFrame(rows)
