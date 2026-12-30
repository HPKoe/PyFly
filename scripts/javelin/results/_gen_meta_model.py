"""Generate the meta-model results of the javelin.

Usage:
    PYTHONPATH=src python scripts/javelin/results/_gen_meta_model.py

Outputs (results/javelin/):
    meta_model_coefficients.csv     mean, 95 % CI and sources of C_D, C_L, C_M against alpha
    meta_model_still_air.csv        best release in still air, mean and 95 % CI
    meta_model_wind_variants.csv    best release per wind direction for every meta variant
    meta_model_wind_polar.csv       best release per wind direction, mean and 95 % CI (full circle)
"""

from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from pyfly.analysis.provenance import model_fingerprint, write_csv
from pyfly.implements.javelin.models import META_CONFIDENCE, META_SOURCES
from pyfly.implements.javelin.studies import meta_model as mm

OUT = "results/javelin"


def main():
    # values without spaces: drag=a,b,...;lift=...
    sources = ";".join(f"{q}={','.join(s)}" for q, s in META_SOURCES.items())
    info = dict(model=model_fingerprint(), confidence=f"{META_CONFIDENCE:g}", sources=sources)
    write_csv(f"{OUT}/meta_model_coefficients.csv", mm.coefficient_table(),
              script="_gen_meta_model.py", **info)
    with ProcessPoolExecutor() as pool:
        variants, still = mm.still_air(map=pool.map)
        wind_variants, polar = mm.wind_polar(map=pool.map)
    run = dict(v0=f"{mm.V0:g}", dt=mm.DT, grid=f"{mm.GRID_STEP:g}", script="_gen_meta_model.py", **info)
    write_csv(f"{OUT}/meta_model_still_air.csv", still, **run)
    write_csv(f"{OUT}/meta_model_wind_variants.csv",
              pd.concat([wind_variants.assign(case="wind"), variants.assign(case="still_air")]),
              phi_step=f"{mm.PHI_STEP:g}", **run)
    write_csv(f"{OUT}/meta_model_wind_polar.csv", polar, phi_step=f"{mm.PHI_STEP:g}",
              v_wind=f"{polar['v_wind'].iloc[0]:g}", **run)
    cols = ["tip_distance_m", "theta_opt", "alpha_opt", "attitude_deg", "sideslip_opt_deg"]
    print(variants[["variant", *cols, "valid"]].round(2).to_string(index=False))
    print(still[[c for c in still.columns if c.split("_ci")[0] in cols and "part" not in c]]
          .round(2).to_string(index=False))
    print(polar[["phi_deg", *cols, "valid"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
