"""Generate results/javelin/wind_sideslip.csv: best yaw (sideslip) angle at
release for every wind direction, with release angle and angle of attack.

Usage:
    PYTHONPATH=src python scripts/javelin/results/_gen_wind_sideslip.py
"""

from concurrent.futures import ProcessPoolExecutor

from pyfly.analysis.provenance import model_fingerprint, write_csv
from pyfly.implements.javelin.studies.sideslip import (
    DT, GRID_STEP, WIND_SPEED, run_wind_directions,
)


def main():
    with ProcessPoolExecutor() as pool:
        df = run_wind_directions(map=pool.map)
    write_csv("results/javelin/wind_sideslip.csv", df, grid=f"{GRID_STEP:g}", dt=DT,
              v_wind=f"{WIND_SPEED:g}", model=model_fingerprint(),
              script="_gen_wind_sideslip.py")
    print(df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
