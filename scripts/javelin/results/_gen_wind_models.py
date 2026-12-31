"""Generate results/javelin/wind_models_polar.csv and wind_models_still_air.csv:
best release per wind direction for every men's javelin model.

Usage:
    PYTHONPATH=src python scripts/javelin/results/_gen_wind_models.py
"""

from concurrent.futures import ProcessPoolExecutor

from pyfly.analysis.provenance import model_fingerprint, write_csv
from pyfly.implements.javelin.studies import wind_models as wm


def main():
    info = dict(v0=f"{wm.V0:g}", dt=wm.DT, grid=f"{wm.GRID_STEP:g}", model=model_fingerprint(),
                script="_gen_wind_models.py")
    with ProcessPoolExecutor() as pool:
        still = wm.still_air(map=pool.map)
        polar = wm.wind_polar(map=pool.map)
    write_csv("results/javelin/wind_models_still_air.csv", still, **info)
    write_csv("results/javelin/wind_models_polar.csv", polar, phi_step=f"{wm.PHI_STEP:g}",
              v_wind=f"{wm.WIND_SPEED:g}", **info)
    print(still[["model", "tip_distance_m", "theta_opt", "alpha_opt", "valid"]].round(2).to_string(index=False))
    key = polar[polar["phi_deg"].isin([0.0, 90.0, 180.0])]
    print(key[["model", "phi_deg", "tip_distance_m", "theta_opt", "alpha_opt", "sideslip_opt_deg",
               "valid"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
