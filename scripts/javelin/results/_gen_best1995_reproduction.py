"""Generate results/javelin/best1995_reproduction.csv: the release optimisation
of Best et al. (1995) repeated with PyFly (studies.best1995_reproduction).

Usage:
    PYTHONPATH=src python scripts/javelin/results/_gen_best1995_reproduction.py
"""

from concurrent.futures import ProcessPoolExecutor

from pyfly.analysis.provenance import model_fingerprint, write_csv
from pyfly.implements.javelin.studies.best1995_reproduction import (
    RELEASE_HEIGHT, SPEED_PER_DEGREE, run)


def main():
    with ProcessPoolExecutor() as pool:
        df = run(map=pool.map)
    write_csv("results/javelin/best1995_reproduction.csv", df, release_height=RELEASE_HEIGHT,
              speed_per_degree=SPEED_PER_DEGREE, model=model_fingerprint(),
              script="_gen_best1995_reproduction.py")
    print(df.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
