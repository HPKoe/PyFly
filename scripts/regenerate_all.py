"""Regenerate all results in the right order, optionally with tables and figures.

Usage:
    PYTHONPATH=src python scripts/regenerate_all.py
    PYTHONPATH=src python scripts/regenerate_all.py --paper-dir build/paper
    PYTHONPATH=src python scripts/regenerate_all.py --implement discus

The first form only writes to ``results/javelin/``.  Tables and figures are written to
``<paper-dir>/tables`` and ``<paper-dir>/figures``.  They are not written by
default, because the manuscript in ``Doc/Paper1`` has to be updated together
with its text.
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

# Order matters: the phase 4 profiles and the property sweeps read
# optimal_vs_v0.csv.
RESULT_STEPS = {"javelin": [
    ["_gen_optimal_vs_v0.py"],
    ["_phase4_profile.py"],
    ["_gen_mens_womens.py"],
    ["_gen_property_sensitivity.py"],
    ["_gen_model_comparison.py"],
    ["_gen_chowdhury_javelins.py"],
    ["_gen_javelin_robustness.py"],
    ["_gen_sideslip.py"],
    ["_gen_wind_sideslip.py"],
    ["_gen_meta_model.py"],
    ["wind_sweep.py", "--validate"],
    ["wind_sweep.py", "--sweep", "--restart", "--output-dir", "results/javelin"],
    ["wind_sweep.py", "--rq4", "--output-dir", "results/javelin"],
    ["wind_sweep.py", "--validate", "--model", "bestbartlett1988"],
    ["wind_sweep.py", "--sweep", "--restart", "--model", "bestbartlett1988",
     "--output-dir", "results/javelin"],
    ["wind_sweep.py", "--rq4", "--model", "bestbartlett1988",
     "--output-dir", "results/javelin"],
    ["wind_sweep.py", "--validate", "--model", "hubbard1987"],
    ["wind_sweep.py", "--sweep", "--restart", "--model", "hubbard1987",
     "--output-dir", "results/javelin"],
    ["wind_sweep.py", "--rq4", "--model", "hubbard1987",
     "--output-dir", "results/javelin"],
], "discus": [
    ["_gen_discus.py"],
]}


def run(step):
    print(f"\n=== {' '.join(step)}", flush=True)
    start = time.time()
    subprocess.run([sys.executable, str(REPO / "scripts" / step[0]), *step[1:]],
                   cwd=REPO, check=True)
    print(f"=== done in {time.time() - start:.0f} s", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Regenerate all results")
    parser.add_argument("--paper-dir", type=Path, default=None,
                        help="also write tables and figures below this folder")
    parser.add_argument("--implement", choices=[*RESULT_STEPS, "all"], default="all",
                        help="regenerate the results of one implement only")
    parser.add_argument("--only-paper", action="store_true",
                        help="use the existing results for tables and figures")
    args = parser.parse_args()
    if args.only_paper and args.paper_dir is None:
        parser.error("--only-paper needs --paper-dir")

    if not args.only_paper:
        chosen = RESULT_STEPS if args.implement == "all" else [args.implement]
        for implement in chosen:
            for step in RESULT_STEPS[implement]:
                run(step)
    if args.paper_dir is not None:
        out = args.paper_dir.resolve()
        run(["_gen_latex_tables.py", "--output-dir", str(out / "tables")])
        run(["_gen_article_figures.py", "--output-dir", str(out / "figures")])
        run(["_gen_javelin_comparison.py", "--output-dir", str(out / "figures")])
        run(["_gen_aero_coefficients_all.py", "--output-dir", str(out / "figures")])
        run(["_gen_meta_model_figures.py", "--output-dir", str(out / "figures")])


if __name__ == "__main__":
    main()
