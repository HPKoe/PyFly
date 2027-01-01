"""Generate the men's vs women's comparison CSVs.

Usage:
    PYTHONPATH=src python scripts/javelin/results/_gen_mens_womens.py

Outputs (the brief named a single file; the two tables have different
schemas, so each gets its own CSV):
    results/javelin/mens_womens.csv           — geometry parameters (parameter, mens, womens, unit)
    results/javelin/mens_womens_flights.csv   — flight comparison (sex, case, ...)
"""

from pyfly.implements.javelin.studies.mens_womens import compare_parameters, compare_flights
from pyfly.implements.javelin.models import DEFAULT_MODEL, DEFAULT_MODEL_WOMEN
from pyfly.analysis.provenance import model_fingerprint, write_csv


def main():
    params_df = compare_parameters()
    flights_df = compare_flights()

    info = {"model": model_fingerprint()}
    write_csv("results/javelin/mens_womens.csv", params_df,
              d_CP="length/2-com_from_tip", **info)
    write_csv("results/javelin/mens_womens_flights.csv", flights_df,
              v0="30.0", models=f"men {DEFAULT_MODEL}, women {DEFAULT_MODEL_WOMEN}", **info)

    print("\nparameters:")
    print(params_df.to_string(index=False))
    print("\nflights:")
    print(flights_df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
