"""Generate the discus results in results/discus/.

Usage:
    PYTHONPATH=src python scripts/discus/results/_gen_discus.py

Outputs: optimum.csv, wind_directions.csv (5 m/s, every 30 deg), spin.csv
and robustness.csv.
"""

from concurrent.futures import ProcessPoolExecutor

from pyfly.analysis.provenance import model_fingerprint, write_csv
from pyfly.implements.discus.studies import DT, SPEED, STARTS, run


def main():
    with ProcessPoolExecutor() as pool:
        tables = run(map=pool.map)
    for name, df in tables.items():
        write_csv(f"results/discus/{name}.csv", df, speed=f"{SPEED:g}",
                  starts=STARTS, dt=DT, model=model_fingerprint(),
                  script="_gen_discus.py")
        print(df.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
