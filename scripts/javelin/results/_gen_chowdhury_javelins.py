"""Generate results/javelin/chowdhury_javelins.csv: best release of the three
javelins of Chowdhury et al. (2013) with their own data and centre of mass.

Usage:
    PYTHONPATH=src python scripts/javelin/results/_gen_chowdhury_javelins.py
"""

from concurrent.futures import ProcessPoolExecutor

from pyfly.analysis.provenance import model_fingerprint, write_csv
from pyfly.implements.javelin.studies.chowdhury_javelins import DT, GRID_STEP, run


def main():
    with ProcessPoolExecutor() as pool:
        df = run(map=pool.map)
    write_csv("results/javelin/chowdhury_javelins.csv", df, grid=f"{GRID_STEP:g}", dt=DT,
              model=model_fingerprint(), script="_gen_chowdhury_javelins.py")
    print(df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
