"""
Wind study: optimal release angles per wind direction.

The calculations are in ``pyfly.implements.javelin.studies.wind_study``; this script runs them,
stores the results and draws the figures.

Usage:
    python scripts/javelin/results/wind_sweep.py --validate   # physical and numerical checks
    python scripts/javelin/results/wind_sweep.py --sweep      # optimum for 72 wind directions
    python scripts/javelin/results/wind_sweep.py --rq4        # spin and pitch rate study
    python scripts/javelin/results/wind_sweep.py --plot       # figures from existing results
    python scripts/javelin/results/wind_sweep.py --all        # everything
    python scripts/javelin/results/wind_sweep.py --sweep --model hubbard1987
        # another aerodynamic model: files get the model name, e.g.
        # wind_sweep_hubbard1987.csv; the standard model keeps the plain names

An interrupted sweep continues where it stopped.  Results made with other
settings or another version of the model are never mixed in: the script stops
and asks for ``--restart`` or another ``--output-dir``.
"""

import argparse
import os
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

from pyfly.analysis.provenance import (
    model_fingerprint, provenance_header, read_csv, read_info, write_csv,
)
from pyfly.implements.javelin.studies.wind_study import (
    GRID_STEP, WIND_SPEED, angular_velocity_study, still_air_reference,
    validation_checks, wind_direction_row,
)
from pyfly.analysis.wind_symmetry import (
    check_mirror_symmetry, wind_velocity_from_direction,
)
from pyfly.implements.javelin.flight import simulate_release
from pyfly.implements.javelin.models import DEFAULT_MODEL, list_models
from pyfly.implements.javelin.params import V0

SWEEP_CSV = "wind_sweep.csv"
RQ4_CSV = "angular_velocity_study.csv"
SYMMETRY_TOL = 1e-3     # [m] range, separately optimised directions
DRIFT_TOL = 0.05        # [m] drift, follows small differences of the angles


# ---------------------------------------------------------------------------
# Sweep with resume
# ---------------------------------------------------------------------------
def result_name(name, model=None):
    """File name of a result: the plain name for the standard model."""
    if model is None or model == DEFAULT_MODEL:
        return name
    stem, suffix = name.rsplit(".", 1)
    return f"{stem}_{model}.{suffix}"


def sweep_settings(v_wind, model=None):
    """Everything that must agree before old rows may be reused."""
    return {"v0": f"{V0:g}", "v_wind": f"{v_wind:g}", "grid": f"{GRID_STEP:g}",
            "model": model_fingerprint(), "aero_model": model or DEFAULT_MODEL}


def load_finished(path, settings):
    """Valid rows of an earlier run with identical settings.

    Raises SystemExit when the file belongs to other settings or cannot be
    read, instead of overwriting or extending it.
    """
    if not path.exists():
        return pd.DataFrame()
    info = read_info(path)
    # Files from before the model option have no aero_model: the standard model.
    info.setdefault("aero_model", DEFAULT_MODEL)
    different = {k: (info.get(k), v) for k, v in settings.items() if info.get(k) != v}
    if different:
        changes = ", ".join(f"{k}: {old} -> {new}" for k, (old, new) in different.items())
        raise SystemExit(f"{path} was made with other settings ({changes}). "
                         f"Use --restart or another --output-dir.")
    try:
        df = read_csv(path)
        return df[df["valid"]]      # failed directions are calculated again
    except (pd.errors.ParserError, pd.errors.EmptyDataError, KeyError) as exc:
        raise SystemExit(f"{path} cannot be read ({exc}). Use --restart.")


def save_rows(path, rows, settings):
    """Replace the file in one step, so an interruption cannot damage it."""
    df = pd.DataFrame(rows).sort_values("phi_deg")
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w") as f:
        f.write(provenance_header(**settings, symmetry_tol=f"{SYMMETRY_TOL:g}",
                                  drift_tol=f"{DRIFT_TOL:g}") + "\n")
        df.to_csv(f, index=False)
    os.replace(tmp, path)
    return df


def run_sweep(out_dir, v_wind=WIND_SPEED, phi_step=5.0, restart=False, jobs=None,
              model=None):
    path = Path(out_dir) / result_name(SWEEP_CSV, model)
    settings = sweep_settings(v_wind, model)
    finished = pd.DataFrame() if restart else load_finished(path, settings)

    phis = np.arange(0.0, 360.0, phi_step)
    rows = finished.to_dict("records")
    done = {row["phi_deg"] for row in rows}
    todo = [phi for phi in phis if phi not in done]
    print(f"Wind sweep ({model or DEFAULT_MODEL}): {v_wind:g} m/s, {len(phis)} directions, "
          f"{len(phis) - len(todo)} already finished")
    if not todo:
        return finished

    if rows:
        ref = {"theta_opt": rows[0]["ref_theta"], "alpha_opt": rows[0]["ref_alpha"],
               "range_opt": rows[0]["ref_range"]}
    else:
        ref = still_air_reference(model=model)
    print(f"  still air: theta*={ref['theta_opt']:.2f} deg, "
          f"alpha*={ref['alpha_opt']:.2f} deg, R*={ref['range_opt']:.3f} m")

    with ProcessPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(wind_direction_row, phi, v_wind, ref, model=model)
                   for phi in todo]
        for n, future in enumerate(as_completed(futures), start=1):
            row = future.result()
            rows.append(row)
            df = save_rows(path, rows, settings)
            print(f"  [{n}/{len(todo)}] phi={row['phi_deg']:3.0f} deg: "
                  f"theta*={row['theta_opt']:.2f}, alpha*={row['alpha_opt']:.2f}, "
                  f"dR={row['delta_range']:+.3f} m"
                  + ("" if row["valid"] else "  INVALID"), flush=True)

    failures = check_mirror_symmetry(df, tol=SYMMETRY_TOL, z_tol=DRIFT_TOL)
    print(f"  mirror symmetry: {'OK' if not failures else 'FAILED'}")
    for failure in failures:
        print(f"    {failure}")
    print(f"written: {path}")
    return df


def run_validation(model=None):
    ref = still_air_reference(model=model)
    results = validation_checks(ref, model=model)
    for name, passed, detail in results:
        print(f"{'PASS' if passed else 'FAIL'}  {name}: {detail}")
    return all(passed for _, passed, _ in results)


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
def _label_compass(ax):
    """Apply a consistent, unambiguous wind-direction convention to a polar axis.

    Wind convention used throughout the sweep: v_wind = V*(-cos(phi), 0, sin(phi)).
      phi =   0 deg -> wind toward -X -> HEADWIND (opposes the throw)
      phi =  90 deg -> wind toward +Z (thrower's right) -> blows to the right
      phi = 180 deg -> wind toward +X -> TAILWIND
      phi = 270 deg -> wind toward -Z (thrower's left) -> blows to the left
    """
    ax.set_theta_zero_location("N")   # 0 deg at the top
    ax.set_theta_direction(-1)        # clockwise
    ax.set_xticks(np.radians([0, 90, 180, 270]))
    ax.set_xticklabels([
        "Headwind\n($0^\\circ$)",
        "Blowing to right\n($90^\\circ$)",
        "Tailwind\n($180^\\circ$)",
        "Blowing to left\n($270^\\circ$)",
    ], fontsize=9)


def plot_results(df_opt, df_rq4, output_dir, model=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    print("\nGenerating figures...")

    fig, ax = plt.subplots(1, 1, subplot_kw={"projection": "polar"}, figsize=(8, 8))
    phi_rad = np.radians(df_opt["phi_deg"])
    ax.plot(phi_rad, df_opt["theta_opt"], "b-o", markersize=3, label=r"$\theta^*$ (release)")
    ax.plot(phi_rad, df_opt["alpha_opt"], "r-s", markersize=3, label=r"$\alpha^*$ (attack)")
    ax.set_title(r"Optimal release ($\theta^*$) and attack ($\alpha^*$) angles "
                 r"vs wind direction $\phi$", pad=24)
    _label_compass(ax)
    ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.1), fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, result_name("polar_theta_alpha.pdf", model)), dpi=150)
    plt.close(fig)
    print("  ✓ polar_theta_alpha.pdf")

    fig, ax = plt.subplots(1, 1, subplot_kw={"projection": "polar"}, figsize=(8, 8))
    scatter = ax.scatter(phi_rad, df_opt["delta_range"], c=df_opt["delta_range"],
                         cmap="RdYlBu", s=40)
    ax.set_title(r"Range change $\Delta\mathcal{R}$ vs wind direction $\phi$", pad=24)
    _label_compass(ax)
    cbar = fig.colorbar(scatter, ax=ax, pad=0.1)
    cbar.set_label(r"$\Delta\mathcal{R}$ [m]")
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, result_name("polar_delta_R.pdf", model)), dpi=150)
    plt.close(fig)
    print("  ✓ polar_delta_R.pdf")

    fig, ax = plt.subplots(1, 1, subplot_kw={"projection": "polar"}, figsize=(8, 8))
    ax.plot(phi_rad, df_opt["gamma_opt"], "g-^", markersize=3, label=r"$\gamma^*=\theta^*+\alpha^*$")
    ax.set_title(r"Optimal attitude $\gamma^*$ vs wind direction $\phi$", pad=24)
    _label_compass(ax)
    ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.1), fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, result_name("polar_gamma.pdf", model)), dpi=150)
    plt.close(fig)
    print("  ✓ polar_gamma.pdf")

    fig = plt.figure(figsize=(12, 8))
    ax = fig.add_subplot(111, projection="3d")
    cardinal = {0: "headwind", 90: "blowing to right (+Z)",
                180: "tailwind", 270: "blowing to left (-Z)"}
    colors = {0: "red", 90: "blue", 180: "green", 270: "orange"}
    ref = df_opt.iloc[0]
    for phi, label in cardinal.items():
        res = simulate_release(
            V0, ref["ref_theta"], ref["ref_alpha"], dt=0.01, model=model,
            wind_velocity=wind_velocity_from_direction(phi, ref["v_wind"]))
        traj = res["y"]
        ax.plot(traj[:, 0], traj[:, 2], traj[:, 1],
                color=colors[phi], label=f"{label} (φ={phi}°)", alpha=0.8)
    ax.set_xlabel("X [m]")
    ax.set_ylabel("Z [m]")
    ax.set_zlabel("Y [m]")
    ax.set_title("3D trajectories at the still-air optimum release")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, result_name("trajectory_3d_overlay.pdf", model)), dpi=150)
    plt.close(fig)
    print("  ✓ trajectory_3d_overlay.pdf")

    if df_rq4 is not None and not df_rq4.empty:
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))
        for idx, wind_label in enumerate(["still", "crosswind"]):
            sub = df_rq4[df_rq4["wind_case"] == wind_label]
            if sub.empty:
                continue
            wa_uniq = sorted(sub["omega_axial"].unique())
            wp_uniq = sorted(sub["omega_pitch"].unique())
            R_mat = sub.pivot_table(
                index="omega_pitch", columns="omega_axial", values="tip_distance_m")
            Wa, Wp = np.meshgrid(wa_uniq, wp_uniq)
            R_vals = R_mat.reindex(index=wp_uniq, columns=wa_uniq).values
            cf = axes[idx].contourf(Wa, Wp, R_vals, levels=20, cmap="viridis")
            axes[idx].set_xlabel(r"Axial $\omega_\parallel$ [rad/s]")
            axes[idx].set_ylabel(r"Pitch $\omega_\perp$ [rad/s]")
            axes[idx].set_title(f"Tip distance [m] — {wind_label}")
            fig.colorbar(cf, ax=axes[idx])
        fig.tight_layout()
        fig.savefig(os.path.join(output_dir, result_name("rq4_contour.pdf", model)), dpi=150)
        plt.close(fig)
        print("  ✓ rq4_contour.pdf")

    print("All figures generated.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Wind study of the javelin throw")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--sweep", action="store_true")
    parser.add_argument("--rq4", action="store_true")
    parser.add_argument("--plot", action="store_true")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--v-wind", type=float, default=WIND_SPEED, help="[m/s]")
    parser.add_argument("--restart", action="store_true",
                        help="discard an existing sweep instead of continuing it")
    parser.add_argument("--jobs", type=int, default=None, help="parallel processes")
    parser.add_argument("--output-dir", default="results/javelin")
    parser.add_argument("--model", default=None, choices=list_models(),
                        help=f"aerodynamic model (default {DEFAULT_MODEL})")
    args = parser.parse_args()
    if not any([args.validate, args.sweep, args.rq4, args.plot, args.all]):
        parser.print_help()
        return

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    model = args.model
    if (args.validate or args.all) and not run_validation(model):
        sys.exit(1)
    if args.sweep or args.all:
        run_sweep(out_dir, args.v_wind, restart=args.restart, jobs=args.jobs,
                  model=model)
    if args.rq4 or args.all:
        df = angular_velocity_study(still_air_reference(model=model),
                                    v_wind=args.v_wind, model=model)
        write_csv(out_dir / result_name(RQ4_CSV, model), df, v0=f"{V0:g}",
                  v_wind=f"{args.v_wind:g}", model=model_fingerprint(),
                  aero_model=model or DEFAULT_MODEL)
    if args.plot or args.all:
        rq4 = out_dir / result_name(RQ4_CSV, model)
        plot_results(read_csv(out_dir / result_name(SWEEP_CSV, model)),
                     read_csv(rq4) if rq4.exists() else None, out_dir, model)


if __name__ == "__main__":
    main()
