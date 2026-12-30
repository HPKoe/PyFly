"""Generate results/javelin/robustness.csv: spread of the distance around the
optimum for random release errors.

Usage:
    PYTHONPATH=src python scripts/javelin/results/_gen_javelin_robustness.py
"""

from concurrent.futures import ProcessPoolExecutor

from pyfly.analysis.provenance import model_fingerprint, write_csv
from pyfly.implements.javelin.studies.robustness import DT, N, run


def main():
    with ProcessPoolExecutor() as pool:
        df = run(map=pool.map)
    write_csv("results/javelin/robustness.csv", df, n=N, dt=DT,
              model=model_fingerprint(), script="_gen_javelin_robustness.py")
    print(df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
