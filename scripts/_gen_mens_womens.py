"""Generate the men's vs women's comparison CSVs.

Usage:
    PYTHONPATH=src python scripts/_gen_mens_womens.py

Outputs (the brief named a single file; the two tables have different
schemas, so each gets its own CSV):
    results/mens_womens.csv           — geometry parameters (parameter, mens, womens, unit)
    results/mens_womens_flights.csv   — flight comparison (sex, case, ...)
"""

import subprocess
from pathlib import Path

from javelin.analysis.mens_womens import compare_parameters, compare_flights


def git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:
        return "unknown"


def _write(path, header, df):
    with open(path, "w") as f:
        f.write(header + "\n")
        df.to_csv(f, index=False)
    print(f"written: {path} ({len(df)} rows)")


def main():
    commit = git_commit()
    params_df = compare_parameters()
    flights_df = compare_flights()

    _write(
        Path("results/mens_womens.csv"),
        f"# provenance: commit={commit} base=men_competition_javelin "
        f"womens_competition_javelin d_CP=length/2-com_from_tip",
        params_df,
    )
    _write(
        Path("results/mens_womens_flights.csv"),
        f"# provenance: commit={commit} v0=30.0 grid=5.0 "
        f"coefficients=per-sex(params) model=corrected-6dof",
        flights_df,
    )

    print("\nparameters:")
    print(params_df.to_string(index=False))
    print("\nflights:")
    print(flights_df.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
