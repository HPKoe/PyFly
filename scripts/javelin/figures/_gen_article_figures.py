"""Generate the article figures from result CSVs (no re-simulation).

Usage:
    PYTHONPATH=src python scripts/javelin/figures/_gen_article_figures.py [--output-dir DIR]

Outputs (default Doc/Papers/Paper_Documentation/figures/, design decision 7):
    aero_coefficients.png   forces and moment of the standard model and gonzalez2019
    profiles_30ms.png       x-y trajectories of the three phase-4 cases + alpha(t) inset
    optimal_vs_v0.png       theta* and R* vs release speed (twin axes)
    wind_polar.png          range, theta*, alpha*, drift against wind direction (polar)
    property_sensitivity.png tip range vs property value (x normalised to nominal)
    mens_womens.png         men's vs women's parameters (ratio) and ranges
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from pyfly.implements.javelin import params

RESULTS = Path("results/javelin")
DEFAULT_OUT = Path("Doc/Papers/Paper_Documentation/figures")

DPI = 150
FIGSIZE = (7.2, 4.6)


def _read(name):
    return pd.read_csv(RESULTS / name, comment="#")


def _save(fig, out_dir, name):
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / name
    fig.savefig(path, dpi=DPI, bbox_inches="tight")
    plt.close(fig)
    print(f"  saved {path} ({path.stat().st_size / 1024:.0f} KB)")


# ---------------------------------------------------------------------------
# 1. Aerodynamic coefficients
# ---------------------------------------------------------------------------
def aero_coefficients(out_dir):
    """Standard model (forces and moment of the reference javelin at
    30 m/s, over its range of data) and the comparison polynomials gonzalez2019."""
    from pyfly.implements.javelin.models import DEFAULT_MODEL, build_model
    hub = build_model(DEFAULT_MODEL, params.DEFAULT_SHELL)
    end = hub.valid_deg[1]
    a = np.linspace(0.0, end, 300)
    q = 0.5 * params.RHO_AIR * 30.0**2

    fig, (left, right) = plt.subplots(1, 2, figsize=(10.0, 4.2))
    left.plot(a, [hub.lift(x) * q for x in a], "C0", lw=1.8, label="lift [N]")
    left.plot(a, [hub.drag(x) * q for x in a], "C1", lw=1.8, label="drag [N]")
    left.plot(a, [hub.moment(x) * q for x in a], "C2", lw=1.8,
              label="moment [N m], + nose up")
    left.set_title(f"standard model {DEFAULT_MODEL} at 30 m/s", fontsize=10)
    left.set_xlim(0, end)

    b = np.linspace(0.0, 90.0, 400)
    area = params.REFERENCE_AREA
    right.plot(b, [params.lift_coefficient_men(x) * q * area for x in b], "C0", lw=1.8,
               label="lift [N]")
    right.plot(b, [params.drag_coefficient_men(x) * q * area for x in b], "C1", lw=1.8,
               label="drag [N]")
    cp = params.DEFAULT_SHELL.com_from_tip - params.DEFAULT_SHELL.length / 2.0
    right.plot(b, [cp * q * area * (params.lift_coefficient_men(x) * np.cos(np.radians(x))
                                    + params.drag_coefficient_men(x) * np.sin(np.radians(x)))
                   for x in b], "C2", lw=1.8, label="moment [N m], + nose up")
    right.set_title("comparison model gonzalez2019 (fixed centre of pressure)", fontsize=10)
    right.set_xlim(0, 90)
    for ax in (left, right):
        ax.axhline(0.0, color="0.4", lw=0.6)
        ax.set_xlabel(r"angle of attack $\alpha$ [deg]")
        ax.grid(alpha=0.3)
        ax.legend(loc="upper left", fontsize=8)
    left.set_ylabel("force [N] or moment [N m]")
    fig.tight_layout()
    _save(fig, out_dir, "aero_coefficients.png")


# ---------------------------------------------------------------------------
# 2. Flight profiles at 30 m/s
# ---------------------------------------------------------------------------
def profiles_30ms(out_dir):
    cases = ["typical", "literature", "model_optimum"]
    labels = {
        "typical": r"typical $\theta=36^\circ,\ \alpha=5^\circ$",
        "literature": r"nose-up comparison $\theta=36^\circ,\ \alpha=8^\circ$",
        "model_optimum": r"model optimum (case c)",
    }
    colors = {"typical": "C0", "literature": "C3", "model_optimum": "C2"}

    fig, ax = plt.subplots(figsize=FIGSIZE)
    inset = None
    for case in cases:
        df = _read(f"phase4_profile_{case}.csv")
        ax.plot(df["x_m"], df["y_m"], color=colors[case], lw=1.6,
                label=labels[case])
        if case == "model_optimum":
            inset = ax.inset_axes([0.56, 0.55, 0.42, 0.42])

    ax.set_xlabel("horizontal distance $x$ [m]")
    ax.set_ylabel("height $y$ [m]")
    # Anchor the legend in the free area below the two lower trajectories
    # so it covers neither the release point nor the arcs.
    ax.legend(fontsize=9, loc="lower left", bbox_to_anchor=(0.28, 0.01))
    ax.grid(alpha=0.3)

    if inset is not None:
        for case in cases:
            df = _read(f"phase4_profile_{case}.csv")
            inset.plot(df["t_s"], df["alpha_total_deg"],
                       color=colors[case], lw=1.2)
        inset.set_xlabel("t [s]", fontsize=7)
        inset.set_ylabel(r"$\alpha$ [deg]", fontsize=7)
        inset.tick_params(labelsize=6)
        inset.set_title(r"$\alpha(t)$", fontsize=7)
        inset.grid(alpha=0.3)

    _save(fig, out_dir, "profiles_30ms.png")


# ---------------------------------------------------------------------------
# 3. Optimum vs release speed
# ---------------------------------------------------------------------------
def optimal_vs_v0(out_dir):
    df = _read("optimal_vs_v0.csv")
    fig, ax1 = plt.subplots(figsize=FIGSIZE)

    ax1.plot(df["v0"], df["tip_distance_m"], "C0-o", ms=4, lw=1.6,
             label=r"$R^*$ (tip)")
    ax1.set_xlabel(r"release speed $v_0$ [m/s]")
    ax1.set_ylabel("optimal tip range [m]", color="C0")
    ax1.tick_params(axis="y", labelcolor="C0")
    ax1.grid(alpha=0.3)

    ax2 = ax1.twinx()
    ax2.plot(df["v0"], df["theta_opt"], "C3-s", ms=4, lw=1.6,
             label=r"$\theta^*$")
    ax2.set_ylabel(r"optimal release angle $\theta^*$ [deg]", color="C3")
    ax2.tick_params(axis="y", labelcolor="C3")

    lines = ax1.get_lines() + ax2.get_lines()
    ax1.legend(lines, [l.get_label() for l in lines], loc="upper left",
               fontsize=9)
    _save(fig, out_dir, "optimal_vs_v0.png")


# ---------------------------------------------------------------------------
# 4. Wind polar
# ---------------------------------------------------------------------------
def wind_polar(out_dir):
    """Best range, release angle, angle of attack and drift against the
    direction the wind comes from (top view, throw towards the top)."""
    df = _read("wind_sweep.csv").sort_values("phi_deg")
    phi = np.radians(np.append(df["phi_deg"].to_numpy(), 360.0))
    ring = np.linspace(0.0, 2.0 * np.pi, 361)

    def closed(col):
        v = df[col].to_numpy()
        return np.append(v, v[0])

    def limits(values, ref, pad):
        lo, hi = min(np.nanmin(values), ref), max(np.nanmax(values), ref)
        return np.floor(lo - pad), np.ceil(hi + pad)

    panels = [
        ("range_opt", "best range [m]", df["ref_range"].iloc[0], "still air"),
        ("theta_opt", r"release angle $\theta^*$ [deg]", df["ref_theta"].iloc[0], "still air"),
        ("alpha_opt", r"angle of attack $\alpha^*$ [deg]", df["ref_alpha"].iloc[0], "still air"),
        ("lateral_drift_z_m", "sideways drift [m] (+ towards +Z)", 0.0, "no drift"),
    ]
    labels = ["0° headwind", "45°", "90°\nfrom the left", "135°", "180° tailwind",
              "225°", "270°\nfrom the right", "315°"]
    fig, axes = plt.subplots(2, 2, figsize=(9.5, 10.0),
                             subplot_kw={"projection": "polar"})
    for ax, (col, title, ref, ref_label) in zip(axes.flat, panels):
        values = closed(col)
        ax.set_theta_zero_location("N")
        ax.set_theta_direction(1)
        ax.set_rlim(*limits(values, ref, 1.0))
        ax.plot(ring, np.full_like(ring, ref), color="0.4", lw=1.0, ls="--")
        ax.plot(phi, values, "C0", lw=1.8)
        ax.set_xticks(np.radians(np.arange(0, 360, 45)))
        ax.set_xticklabels(labels, fontsize=8)
        ax.tick_params(axis="x", pad=8)
        ax.tick_params(axis="y", labelsize=7)
        ax.set_rlabel_position(247.5)
        ax.grid(alpha=0.3)
        ax.set_title(title, pad=26, fontsize=10)
        ax.text(np.radians(160), ref, ref_label, fontsize=7, color="0.3",
                ha="right", va="bottom")
    fig.subplots_adjust(top=0.93, bottom=0.04, left=0.07, right=0.93,
                        hspace=0.42, wspace=0.42)
    _save(fig, out_dir, "wind_polar.png")


# ---------------------------------------------------------------------------
# 5. Property sensitivity
# ---------------------------------------------------------------------------
def property_sensitivity(out_dir):
    df = _read("property_sensitivity.csv")
    nominal = {"mass_scale": 1.0, "length_scale": 1.0,
               "com_shift": 0.935859, "inertia_scale": 1.0}
    labels = {
        "mass_scale": "mass",
        "length_scale": "length",
        "com_shift": "COM position",
        "inertia_scale": r"$I_\perp$",
    }

    fig, ax = plt.subplots(figsize=FIGSIZE)
    for i, (param, grp) in enumerate(df.groupby("parameter", sort=False)):
        x = grp["value"].to_numpy() / nominal[param]
        y = grp["tip_range_m"].to_numpy()
        ax.plot(x, y, "-o", ms=5, lw=1.6, label=labels[param])

    ax.set_xlabel("property value / nominal [-]")
    ax.set_ylabel("tip range at reference release [m]")
    ax.legend(fontsize=9)
    ax.grid(alpha=0.3)
    _save(fig, out_dir, "property_sensitivity.png")


# ---------------------------------------------------------------------------
# 6. Men's vs women's
# ---------------------------------------------------------------------------
def mens_womens(out_dir):
    params_df = _read("mens_womens.csv")
    flights_df = _read("mens_womens_flights.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.4, 4.4))

    ratio = 100.0 * params_df["womens"] / params_df["mens"]
    x = np.arange(len(params_df))
    ax1.bar(x, ratio, color="C3", alpha=0.85)
    ax1.axhline(100.0, color="0.3", ls="--", lw=1.0)
    ax1.set_xticks(x)
    ax1.set_xticklabels(params_df["parameter"], rotation=30, ha="right")
    ax1.set_ylabel("women / men [%]")
    ax1.set_title("geometry parameters", fontsize=10)
    ax1.grid(axis="y", alpha=0.3)

    sexes = ["men", "women"]
    cases = ["optimum", "reference"]
    width = 0.36
    for j, case in enumerate(cases):
        vals = [
            flights_df[(flights_df["sex"] == s) & (flights_df["case"] == case)]
            ["tip_range_m"].iloc[0]
            for s in sexes
        ]
        xs = np.arange(2) + (j - 0.5) * width
        ax2.bar(xs, vals, width=width,
                label=case, color=["C0", "C2"][j], alpha=0.85)
    ax2.set_xticks(np.arange(2))
    ax2.set_xticklabels(sexes)
    ax2.set_ylabel("tip range [m]")
    ax2.set_ylim(0, 1.1 * flights_df["tip_range_m"].max())
    ax2.set_title(r"flight range at $v_0=30$ m/s", fontsize=10)
    ax2.legend(fontsize=9)
    ax2.grid(axis="y", alpha=0.3)

    fig.tight_layout()
    _save(fig, out_dir, "mens_womens.png")


FIGURES = [
    aero_coefficients,
    profiles_30ms,
    optimal_vs_v0,
    wind_polar,
    property_sensitivity,
    mens_womens,
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default=str(DEFAULT_OUT))
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    print(f"Generating {len(FIGURES)} figures in {out_dir}/")
    for fn in FIGURES:
        fn(out_dir)
    print("done")


if __name__ == "__main__":
    main()
