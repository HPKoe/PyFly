"""Generate results/javelin/model_comparison.csv: best release per aerodynamic model.

Usage:
    PYTHONPATH=src python scripts/javelin/results/_gen_model_comparison.py
"""

from concurrent.futures import ProcessPoolExecutor

from pyfly.analysis.provenance import model_fingerprint, write_csv
from pyfly.implements.javelin.studies.model_comparison import GRID_STEP, compare_models


def main():
    with ProcessPoolExecutor() as pool:
        df = compare_models(map=pool.map)
    write_csv("results/javelin/model_comparison.csv", df, grid=f"{GRID_STEP:g}",
              model=model_fingerprint(), script="_gen_model_comparison.py")
    print(df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
