"""Generate the seven article figures from result CSVs (no re-simulation).

Usage:
    PYTHONPATH=src python scripts/_gen_article_figures.py [--output-dir DIR]

Outputs (default Doc/Paper1/figures/, design decision 7):
    aero_coefficients.png   C_D(alpha), C_L(alpha) with validity band
    profiles_30ms.png       x-y trajectories of the three phase-4 cases + alpha(t) inset
    optimal_vs_v0.png       theta* and R* vs release speed (twin axes)
    wind_polar.png          theta*(phi) and dR(phi) polar panels (0 deg = headwind)
    property_sensitivity.png tip range vs property value (x normalised to nominal)
    mens_womens.png         men's vs women's parameters (ratio) and ranges
    athlete_scatter.png     parabolic vs 6-DOF range, 28 athletes, y = x line
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from javelin.physics import params

RESULTS = Path("results")
DEFAULT_OUT = Path("Doc/Paper1/figures")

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
    a = np.linspace(-15.0, 90.0, 400)
    cd = np.array([params.drag_coefficient_men(x) for x in a])
    cl = np.array([params.lift_coefficient_men(x) for x in a])

    fig, ax = plt.subplots(figsize=FIGSIZE)
    ax.axvspan(0.0, 90.0, color="0.9", zorder=0, label="validity band")
    ax.plot(a, cd, "C0", lw=1.8, label=r"$C_D(\alpha)$")
    ax.plot(a, cl, "C3", lw=1.8, label=r"$C_L(\alpha)$")
    ax.axhline(0.0, color="0.4", lw=0.6)
    ax.set_xlabel(r"angle of attack $\alpha$ [deg]")
    ax.set_ylabel("coefficient [-]")
    ax.set_xlim(-15, 90)
    ax.legend(loc="upper left", fontsize=9)
    ax.grid(alpha=0.3)
    _save(fig, out_dir, "aero_coefficients.png")


# ---------------------------------------------------------------------------
# 2. Flight profiles at 30 m/s
# ---------------------------------------------------------------------------
def profiles_30ms(out_dir):
    cases = ["athlete", "literature", "model_optimum"]
    labels = {
        "athlete": r"athlete $\theta=36^\circ,\ \alpha=5^\circ$",
        "literature": r"literature $\theta=36^\circ,\ \alpha=8^\circ$",
        "model_optimum": r"model optimum (case c)",
    }
    colors = {"athlete": "C0", "literature": "C3", "model_optimum": "C2"}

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
    df = _read("wind_sweep.csv").sort_values("phi_deg")
    phi = np.radians(df["phi_deg"].to_numpy())
    theta = df["theta_opt"].to_numpy()
    dR = df["delta_range"].to_numpy()

    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.8),
                             subplot_kw={"projection": "polar"})

    ax = axes[0]
    ax.plot(phi, theta, "C0", lw=1.8)
    ax.fill(phi, theta, color="C0", alpha=0.15)
    ax.set_thetamin(0)
    ax.set_thetamax(360)
    # theta* varies by only about a degree: bound the radial axis so the
    # variation is visible instead of a featureless circle.
    r_lo = np.floor(np.nanmin(theta) * 2) / 2 - 0.3
    r_hi = np.ceil(np.nanmax(theta) * 2) / 2 + 0.3
    ax.set_ylim(r_lo, r_hi)
    ax.set_rticks(np.arange(np.ceil(r_lo * 2) / 2, r_hi, 0.5))
    ax.set_title(r"optimal release angle $\theta^*(\varphi)$", pad=18,
                 fontsize=10)
    ax.set_rlabel_position(150)
    ax.grid(alpha=0.3)

    ax = axes[1]
    # Radial shift so negative dR values are representable; the reference
    # circle marks dR = 0.
    shift = -np.nanmin(dR) + 0.05
    r = dR + shift
    ax.plot(phi, r, "C3", lw=1.8)
    ax.fill(phi, r, color="C3", alpha=0.15)
    ax.plot(np.linspace(0, 2 * np.pi, 200),
            np.full(200, shift), "k--", lw=1.0)
    ax.text(np.pi / 2, shift, "  dR = 0", fontsize=8, color="k")
    ax.set_thetamin(0)
    ax.set_thetamax(360)
    ax.set_title(r"range change $\Delta R(\varphi)$ [m]", pad=18, fontsize=10)
    ax.set_rlabel_position(150)
    ax.grid(alpha=0.3)

    # Radial ticks labelled with the true dR values
    ticks_dR = np.array([-1.5, -1.0, -0.5, 0.0])
    ax.set_ylim(0.0, shift + np.nanmax(dR) + 0.1)
    ax.set_yticks(shift + ticks_dR)
    ax.set_yticklabels([f"{t:+.1f}" for t in ticks_dR], fontsize=7)

    fig.text(0.5, 0.01, r"$\varphi=0^\circ$: headwind; symmetric about $0^\circ$-$180^\circ$",
             ha="center", fontsize=9)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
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


# ---------------------------------------------------------------------------
# 7. Athlete scatter: parabolic vs 6-DOF
# ---------------------------------------------------------------------------
def athlete_scatter(out_dir):
    df = _read("athlete_validation.csv")
    x = df["range_projectile"].to_numpy()
    y = df["range_tip"].to_numpy()

    fig, ax = plt.subplots(figsize=(5.6, 5.2))
    lo = min(x.min(), y.min()) - 2.0
    hi = max(x.max(), y.max()) + 2.0
    ax.plot([lo, hi], [lo, hi], "k--", lw=1.0, label=r"$y = x$")
    ax.scatter(x, y, s=42, color="C0", alpha=0.85, zorder=3,
               label=f"n = {len(df)} athletes")
    ax.set_xlim(lo, hi)
    ax.set_ylim(lo, hi)
    ax.set_xlabel("parabolic range [m]")
    ax.set_ylabel("6-DOF tip range [m]")
    ax.set_aspect("equal", adjustable="box")
    ax.legend(fontsize=9, loc="upper left")
    ax.grid(alpha=0.3)
    _save(fig, out_dir, "athlete_scatter.png")


FIGURES = [
    aero_coefficients,
    profiles_30ms,
    optimal_vs_v0,
    wind_polar,
    property_sensitivity,
    mens_womens,
    athlete_scatter,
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
