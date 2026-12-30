"""Generate the optimal release angles versus release speed and height.

Usage:
    PYTHONPATH=src python scripts/javelin/results/_gen_optimal_vs_v0.py

Outputs:
    results/javelin/optimal_vs_v0.csv        optimum for 24-34 m/s
    results/javelin/height_sensitivity.csv   optimum for release heights 1.8-2.2 m
"""

from concurrent.futures import ProcessPoolExecutor

from pyfly.analysis.provenance import model_fingerprint, write_csv
from pyfly.implements.javelin.studies.release_speed import GRID_STEP, height_sweep, speed_sweep


def main():
    info = {"grid": f"{GRID_STEP:g}", "model": model_fingerprint(),
            "script": "_gen_optimal_vs_v0.py"}
    with ProcessPoolExecutor() as pool:
        speeds = speed_sweep(map=pool.map)
        heights = height_sweep(map=pool.map)
    write_csv("results/javelin/optimal_vs_v0.csv", speeds, **info)
    write_csv("results/javelin/height_sensitivity.csv", heights, **info)
    columns = ["theta_opt", "alpha_pitch_opt", "tip_distance_m", "valid"]
    print(speeds[["v0", *columns]].round(3).to_string(index=False))
    print(heights[["release_height", *columns]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
