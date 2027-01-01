"""Meta-model of the javelin coefficients and the best release with confidence
intervals.

The meta-model (``models.meta_statistics``) is the mean of the plausible
measured data sets of the men's new-rules javelin, with the 95 % confidence
interval of the mean.  Its uncertainty is carried to the best release by
linearised propagation (delta method): each coefficient is moved by one
standard error up and down (models ``meta_<q>_hi`` / ``meta_<q>_lo``), the
optimum is searched again, and

    half-width = sqrt( sum_q ( t_q * (x_hi,q - x_lo,q) / 2 )^2 )

with Student's t_q for n_q - 1 degrees of freedom, n_q the smallest number of
sources of coefficient q over 0-30 deg (conservative).  The
three coefficients are treated as independent.  Near a flat optimum the
angles can jump between neighbouring peaks (Best et al. 1995 report double
peaks); the half-width then describes this spread rather than a smooth error.

Angles: release angle theta (flight path above the horizontal), angle of
attack alpha (javelin axis against the flight path, positive nose above it),
attitude theta + alpha (javelin axis above the horizontal), yaw angle beta
against the ground (positive with the nose towards +Z).
"""

import numpy as np
import pandas as pd
from scipy.stats import t as student_t

from pyfly.implements.javelin.flight import simulate_release
from pyfly.implements.javelin.models import META_CONFIDENCE, META_SOURCES, meta_statistics
from pyfly.implements.javelin.range_optimizer import maximize_range
from pyfly.implements.javelin.studies.sideslip import WIND_SPEED, wind_direction_optimum

QUANTITIES = tuple(META_SOURCES)
VARIANTS = ("meta", *(f"meta_{q}_{tag}" for q in QUANTITIES for tag in ("hi", "lo")))
V0 = 30.0
PHI_STEP = 15.0
ALPHA_BOUNDS = (-25.0, 25.0)       # wider than the default: the optimum lies near -11 deg
GRID_STEP = 5.0
DT = 0.002
#: Result columns that get a confidence interval.
OUTPUTS = ("tip_distance_m", "theta_opt", "alpha_opt", "attitude_deg", "sideslip_opt_deg")


def t_factor(quantity):
    n = int(meta_statistics()[quantity]["n"].min())
    return float(student_t.ppf(0.5 + META_CONFIDENCE / 2.0, n - 1))


def coefficient_table():
    """One row per angle: mean, confidence interval and every source, per coefficient."""
    stats = meta_statistics()
    frame = pd.DataFrame({"alpha_deg": stats["drag"]["alpha"]})
    for q, st in stats.items():
        frame[f"{q}_n"] = st["n"]
        frame[f"{q}_mean"] = st["mean"]
        frame[f"{q}_ci_lo"] = st["mean"] - st["half_width"]
        frame[f"{q}_ci_hi"] = st["mean"] + st["half_width"]
        for name, row in zip(st["sources"], st["values"]):
            frame[f"{q}_{name}"] = row
    return frame


def still_air_case(variant, v0=V0):
    opt = maximize_range(v0, model=variant, alpha_bounds=ALPHA_BOUNDS,
                         grid_theta_step=GRID_STEP, grid_alpha_step=GRID_STEP)
    res = simulate_release(v0, opt["theta_opt"], opt["alpha_opt"], model=variant, dt=DT)
    return {"variant": variant, "phi_deg": np.nan, "v_wind": 0.0,
            "theta_opt": opt["theta_opt"], "alpha_opt": opt["alpha_opt"],
            "attitude_deg": opt["theta_opt"] + opt["alpha_opt"], "sideslip_opt_deg": 0.0,
            "tip_distance_m": res["tip_distance"], "lateral_m": 0.0,
            "alpha_max_deg": res["alpha_max_deg"], "valid": not res["out_of_validity"]}


def wind_case(phi, variant, v_wind=WIND_SPEED):
    row = wind_direction_optimum(phi, variant, v_wind=v_wind, v0=V0)
    keep = ("phi_deg", "v_wind", "theta_opt", "alpha_opt", "sideslip_opt_deg",
            "tip_distance_m", "lateral_m", "alpha_max_deg", "valid")
    out = {"variant": variant, **{k: row[k] for k in keep}}
    out["attitude_deg"] = out["theta_opt"] + out["alpha_opt"]
    return out


def combine(variants):
    """Mean model and confidence half-width per output from the variant rows of one case."""
    by = variants.set_index("variant")
    mean = by.loc["meta"]
    row = {"phi_deg": mean["phi_deg"], "v_wind": mean["v_wind"],
           "lateral_m": mean["lateral_m"], "alpha_max_deg": mean["alpha_max_deg"],
           "valid": bool(by["valid"].all())}
    for out in OUTPUTS:
        parts = {q: t_factor(q) * (by.loc[f"meta_{q}_hi", out] - by.loc[f"meta_{q}_lo", out]) / 2.0
                 for q in QUANTITIES}
        half = float(np.sqrt(sum(p**2 for p in parts.values())))
        row[out] = float(mean[out])
        row[f"{out}_ci_lo"] = float(mean[out]) - half
        row[f"{out}_ci_hi"] = float(mean[out]) + half
        for q, p in parts.items():
            row[f"{out}_part_{q}"] = abs(float(p))
    return row


def still_air(map=map):
    """Variant rows and the combined row in still air."""
    variants = pd.DataFrame(list(map(still_air_case, VARIANTS)))
    return variants, pd.DataFrame([combine(variants)])


def wind_polar(map=map, phi_step=PHI_STEP, v_wind=WIND_SPEED):
    """Variant rows (0-180 deg) and combined rows for the full circle.

    The javelin is symmetric, so 180-360 deg is the mirror image: phi -> 360 - phi,
    the yaw angle and the sideways landing point change sign."""
    phis = np.arange(0.0, 180.0 + 1e-9, phi_step)
    cases = [(phi, v) for phi in phis for v in VARIANTS]
    variants = pd.DataFrame(list(map(wind_case, *zip(*cases), [v_wind] * len(cases))))
    rows = [combine(group) for _, group in variants.groupby("phi_deg")]
    half = pd.DataFrame(rows)
    mirror = half[(half["phi_deg"] > 0.0) & (half["phi_deg"] < 180.0)].copy()
    mirror["phi_deg"] = 360.0 - mirror["phi_deg"]
    for col in ("sideslip_opt_deg", "sideslip_opt_deg_ci_lo", "sideslip_opt_deg_ci_hi", "lateral_m"):
        mirror[col] = -mirror[col]
    mirror[["sideslip_opt_deg_ci_lo", "sideslip_opt_deg_ci_hi"]] = \
        mirror[["sideslip_opt_deg_ci_hi", "sideslip_opt_deg_ci_lo"]].to_numpy()
    full = pd.concat([half, mirror]).sort_values("phi_deg").reset_index(drop=True)
    return variants, full
