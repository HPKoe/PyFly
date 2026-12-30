"""Generate results/javelin/sideslip.csv: throws with a yaw (sideslip) angle at release.

Usage:
    PYTHONPATH=src python scripts/javelin/results/_gen_sideslip.py
"""

from concurrent.futures import ProcessPoolExecutor

from pyfly.analysis.provenance import model_fingerprint, write_csv
from pyfly.implements.javelin.studies.sideslip import DT, GRID_STEP, run


def main():
    with ProcessPoolExecutor() as pool:
        df = run(map=pool.map)
    write_csv("results/javelin/sideslip.csv", df, grid=f"{GRID_STEP:g}", dt=DT,
              model=model_fingerprint(), script="_gen_sideslip.py")
    print(df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
