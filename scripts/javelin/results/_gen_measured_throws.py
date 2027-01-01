"""Generate results/javelin/measured_throws.csv and measured_throws_summary.csv:
measured throws simulated with their release values (regression test).

Usage:
    PYTHONPATH=src python scripts/javelin/results/_gen_measured_throws.py
"""

from concurrent.futures import ProcessPoolExecutor

from pyfly.analysis.provenance import model_fingerprint, write_csv
from pyfly.implements.javelin.studies.measured_throws import DT, run, summary


def main():
    with ProcessPoolExecutor() as pool:
        df = run(map=pool.map)
    info = dict(dt=DT, pitch_rate=0, model=model_fingerprint(), script="_gen_measured_throws.py")
    write_csv("results/javelin/measured_throws.csv", df, **info)
    table = summary(df)
    write_csv("results/javelin/measured_throws_summary.csv", table, **info)
    print(df[["throw", "model", "yaw_deg", "distance_m", "predicted_m", "error_m", "valid"]]
          .round(2).to_string(index=False))
    print(table.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
