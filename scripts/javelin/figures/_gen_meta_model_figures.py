"""Figures of the javelin meta-model.  Reads only results/javelin/meta_model_*.csv.

Usage:
    PYTHONPATH=src python scripts/javelin/figures/_gen_meta_model_figures.py [--output-dir DIR]

Outputs (default Doc/figures/):
    meta_model_coefficients.png   C_D, C_L, C_M of the sources, their mean and the 95 % CI
    meta_model_polar.png          best range, release angle, angle of attack, attitude and
                                  yaw angle against the wind direction, mean and 95 % CI
    standard_model_polar.png      the same for the standard model (best1995_a86, from
                                  wind_sideslip.csv), with the meta-model and its CI behind
    wind_models_polar.png         the same for the men's models, one line each, without
                                  the Chowdhury models (wind_models_polar.csv)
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
DEFAULT_OUT = Path("Doc/figures")
DPI = 200
INK, MUTED, GRID = "#1f2328", "#59636e", "#d8dee4"
MEAN, BAND = "#257de0", "#257de0"
# Colour of each source family, as in javelin_aero_coefficients_all.png.
FAMILY = {"best1995": "#00b894", "bestbartlett1988": "#257de0", "blocken2024": "#ee7fac",
          "chowdhury2013": "#f47230"}
STYLE = {"best1995_a86": "-", "best1995_n86": "--", "chowdhury2013_hart": "-",
         "chowdhury2013_master": "--", "chowdhury2013_airglider": ":"}

plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False})


def _read(name):
    return pd.read_csv(RESULTS / name, comment="#")


def coefficients(out_dir):
    df = _read("meta_model_coefficients.csv")
    shell = params.DEFAULT_SHELL
    scale = {"drag": 1.0 / shell.planform_area, "lift": 1.0 / shell.planform_area,
             "moment": 1.0 / (shell.planform_area * shell.length)}
    titles = {"drag": "Drag coefficient $C_D$", "lift": "Lift coefficient $C_L$",
              "moment": "Moment coefficient $C_M$ about the centre of mass\n(+ nose up, − nose down)"}
    fig, axs = plt.subplots(1, 3, figsize=(14, 4.9))
    a = df["alpha_deg"]
    for ax, q in zip(axs, ("drag", "lift", "moment")):
        k = scale[q]
        sources = [c[len(q) + 1:] for c in df.columns
                   if c.startswith(f"{q}_") and c.split("_", 1)[1] not in ("n", "mean", "ci_lo", "ci_hi")]
        for name in sources:
            family = next(f for f in FAMILY if name.startswith(f))
            ax.plot(a, df[f"{q}_{name}"] * k, color=FAMILY[family], ls=STYLE.get(name, "-"),
                    lw=1.1, alpha=0.75, label=name)
        ax.fill_between(a, df[f"{q}_ci_lo"] * k, df[f"{q}_ci_hi"] * k, color=BAND, alpha=0.16,
                        lw=0, label="95 % confidence interval of the mean")
        ax.plot(a, df[f"{q}_mean"] * k, color=INK, lw=2.4, label="Meta-model (mean)")
        if q == "moment":
            ax.axhline(0.0, color=MUTED, lw=0.8)
        n_lo, n_hi = int(df[f"{q}_n"].min()), int(df[f"{q}_n"].max())
        n_text = f"n = {n_hi}" if n_lo == n_hi else f"n = {n_hi}–{n_lo}"
        ax.set_title(f"{titles[q]}   ({n_text})", fontsize=10, loc="left")
        ax.set_xlabel("Angle of attack α [°]")
        ax.set_xlim(0, 30)
        ax.grid(True, color=GRID, lw=0.6)
        ax.legend(fontsize=7, frameon=False, loc="upper left" if q != "moment" else "lower left")
    fig.suptitle("Meta-model of the men's javelin coefficients from all plausible measurements (0–30°)",
                 fontsize=12, x=0.01, ha="left")
    fig.text(0.01, 0.01,
             f"Reference: PyFly men's javelin, A = {shell.planform_area:.4f} m², l = {shell.length:.2f} m, "
             "moment about the centre of mass at 1.06 m.  Not included: hubbard1987 (forces of old-rules "
             "javelins, estimated moment), moment of blocken2024 (= hubbard1987) and of chowdhury2013 "
             "(reference point not the centre of mass), drag of bestbartlett1988 (assumed shape), "
             "gonzalez2019 (CFD), Chiu 2009 (model); chowdhury2013 only up to 20° (drag no longer rises above, "
             "25° = 30°).  Interval: Student t with n − 1 degrees of freedom per angle.",
             fontsize=7.2, color=MUTED, wrap=True)
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    _save(fig, out_dir, "meta_model_coefficients.png")


def polar(out_dir):
    df = _read("meta_model_wind_polar.csv").sort_values("phi_deg")
    still = _read("meta_model_still_air.csv").iloc[0]
    phi = np.radians(np.append(df["phi_deg"].to_numpy(), 360.0))
    ring = np.linspace(0.0, 2.0 * np.pi, 361)

    def closed(col):
        v = df[col].to_numpy()
        return np.append(v, v[0])

    panels = [
        ("tip_distance_m", "Range [m]", still["tip_distance_m"]),
        ("theta_opt", r"Release angle $\theta^*$ [°]", still["theta_opt"]),
        ("alpha_opt", r"Angle of attack $\alpha^*$ [°]", still["alpha_opt"]),
        ("attitude_deg", r"Attitude angle $\theta^* + \alpha^*$ [°]", still["attitude_deg"]),
        ("sideslip_opt_deg", r"Yaw angle $\beta^*$ [°] (+ tip towards +Z)", 0.0),
    ]
    labels = ["0°\nheadwind", "45°", "90°\nfrom\nthe left", "135°", "180°\ntailwind",
              "225°", "270°\nfrom\nthe right", "315°"]
    fig = plt.figure(figsize=(14, 9.6))
    for i, (col, title, ref) in enumerate(panels):
        ax = fig.add_subplot(2, 3, i + 1, projection="polar")
        lo, hi, mid = closed(f"{col}_ci_lo"), closed(f"{col}_ci_hi"), closed(col)
        r_lo = np.floor(min(np.nanmin(lo), ref) - 1.0)
        r_hi = np.ceil(max(np.nanmax(hi), ref) + 1.0)
        ax.set_theta_zero_location("N")
        ax.set_theta_direction(1)
        ax.set_rlim(r_lo, r_hi)
        ax.fill_between(phi, lo, hi, color=BAND, alpha=0.18, lw=0)
        ax.plot(ring, np.full_like(ring, ref), color=MUTED, lw=1.0, ls="--")
        ax.plot(phi, mid, color=MEAN, lw=2.0)
        ax.set_xticks(np.radians(np.arange(0, 360, 45)))
        ax.set_xticklabels(labels, fontsize=7.5)
        ax.tick_params(axis="x", pad=11)
        ax.tick_params(axis="y", labelsize=7)
        ax.set_rlabel_position(247.5)
        ax.grid(color=GRID, lw=0.6)
        ax.set_title(title, pad=22, fontsize=10)
    ax = fig.add_subplot(2, 3, 6)
    ax.axis("off")
    s = still
    text = ("Still air (dashed), mean and 95 % CI:\n"
            f"  Range {s['tip_distance_m']:.2f} m  [{s['tip_distance_m_ci_lo']:.1f}; {s['tip_distance_m_ci_hi']:.1f}]\n"
            f"  θ* {s['theta_opt']:.1f}°  [{s['theta_opt_ci_lo']:.1f}; {s['theta_opt_ci_hi']:.1f}]\n"
            f"  α* {s['alpha_opt']:.1f}°  [{s['alpha_opt_ci_lo']:.1f}; {s['alpha_opt_ci_hi']:.1f}]\n"
            f"  θ*+α* {s['attitude_deg']:.1f}°  [{s['attitude_deg_ci_lo']:.1f}; {s['attitude_deg_ci_hi']:.1f}]\n\n"
            f"Contributions to the CI half-width of the range (still air):\n"
            f"  drag ±{s['tip_distance_m_part_drag']:.1f} m, lift ±{s['tip_distance_m_part_lift']:.1f} m, "
            f"moment ±{s['tip_distance_m_part_moment']:.1f} m\n\n"
            f"Wind {df['v_wind'].iloc[0]:g} m/s, v₀ = 30 m/s, release height {params.RELEASE_HEIGHT:g} m;\n"
            "θ, α and β optimised together, pitch rate 0.\n"
            "Blue band: 95 % CI from linear error propagation\n"
            "(each coefficient ±1 standard error, effect × t with\n"
            " the smallest n of the coefficient over 0–30°).\n"
            "180–360° mirrored (symmetric javelin).")
    if not df["valid"].all():
        bad = ", ".join(f"{p:g}°" for p in df.loc[~df["valid"].astype(bool), "phi_deg"])
        text += f"\nAt {bad} one variant reaches the end of the data (30°)."
    ax.text(0.0, 1.0, text, va="top", fontsize=8.5, color=INK, family="DejaVu Sans")
    fig.suptitle("Optimal release with the meta-model against the wind direction, with 95 % confidence interval",
                 fontsize=12, x=0.01, y=0.985, ha="left")
    fig.subplots_adjust(top=0.86, bottom=0.06, left=0.045, right=0.96, hspace=0.45, wspace=0.35)
    _save(fig, out_dir, "meta_model_polar.png")


STANDARD = "best1995_a86"
STANDARD_COLOUR = FAMILY["best1995"]


def polar_standard(out_dir):
    """Best release of the standard model per wind direction (72 directions,
    computed, not mirrored), with the meta-model mean and its 95 % CI behind."""
    ws = _read("wind_sideslip.csv")
    std = ws[ws["model"] == STANDARD].sort_values("phi_deg").copy()
    std["attitude_deg"] = std["theta_opt"] + std["alpha_opt"]
    comp = _read("model_comparison.csv")
    still = comp[(comp["model"] == STANDARD) & (comp["speed_per_degree"] == 0.0)].iloc[0]
    still_att = still["theta_opt"] + still["alpha_opt"]
    meta = _read("meta_model_wind_polar.csv").sort_values("phi_deg")
    ring = np.linspace(0.0, 2.0 * np.pi, 361)

    def closed(df, col):
        return (np.radians(np.append(df["phi_deg"].to_numpy(), 360.0)),
                np.append(df[col].to_numpy(), df[col].iloc[0]))

    panels = [
        ("tip_distance_m", "Range [m]", still["tip_distance_m"]),
        ("theta_opt", r"Release angle $\theta^*$ [°]", still["theta_opt"]),
        ("alpha_opt", r"Angle of attack $\alpha^*$ [°]", still["alpha_opt"]),
        ("attitude_deg", r"Attitude angle $\theta^* + \alpha^*$ [°]", still_att),
        ("sideslip_opt_deg", r"Yaw angle $\beta^*$ [°] (+ tip towards +Z)", 0.0),
    ]
    labels = ["0°\nheadwind", "45°", "90°\nfrom\nthe left", "135°", "180°\ntailwind",
              "225°", "270°\nfrom\nthe right", "315°"]
    fig = plt.figure(figsize=(14, 9.6))
    for i, (col, title, ref) in enumerate(panels):
        ax = fig.add_subplot(2, 3, i + 1, projection="polar")
        phi_s, v_s = closed(std, col)
        phi_m, lo = closed(meta, f"{col}_ci_lo")
        _, hi = closed(meta, f"{col}_ci_hi")
        _, mid = closed(meta, col)
        span = np.concatenate([v_s, lo, hi, [ref]])
        ax.set_theta_zero_location("N")
        ax.set_theta_direction(1)
        ax.set_rlim(np.floor(np.nanmin(span) - 1.0), np.ceil(np.nanmax(span) + 1.0))
        ax.fill_between(phi_m, lo, hi, color=BAND, alpha=0.13, lw=0,
                        label="Meta-model, 95 % CI")
        ax.plot(phi_m, mid, color=MEAN, lw=1.2, alpha=0.8, label="Meta-model, mean")
        ax.plot(ring, np.full_like(ring, ref), color=MUTED, lw=1.0, ls="--",
                label=f"{STANDARD}, still air")
        ax.plot(phi_s, v_s, color=STANDARD_COLOUR, lw=2.2, label=f"{STANDARD} (standard)")
        ax.set_xticks(np.radians(np.arange(0, 360, 45)))
        ax.set_xticklabels(labels, fontsize=7.5)
        ax.tick_params(axis="x", pad=11)
        ax.tick_params(axis="y", labelsize=7)
        ax.set_rlabel_position(247.5)
        ax.grid(color=GRID, lw=0.6)
        ax.set_title(title, pad=22, fontsize=10)
        if i == 0:
            handles, names = ax.get_legend_handles_labels()
    ax = fig.add_subplot(2, 3, 6)
    ax.axis("off")
    ax.legend(handles[::-1], names[::-1], loc="upper left", frameon=False, fontsize=8.5)

    def at(phi):
        return std[np.isclose(std["phi_deg"], phi)].iloc[0]
    head, side, tail = at(0.0), at(90.0), at(180.0)
    text = (f"{STANDARD}, v₀ = 30 m/s, Wind {std['v_wind'].iloc[0]:g} m/s:\n"
            f"  Still air   {still['tip_distance_m']:.2f} m, θ* {still['theta_opt']:.1f}°, α* {still['alpha_opt']:.1f}°\n"
            f"  Headwind    {head['tip_distance_m']:.2f} m, θ* {head['theta_opt']:.1f}°, α* {head['alpha_opt']:.1f}°\n"
            f"  Crosswind   {side['tip_distance_m']:.2f} m, θ* {side['theta_opt']:.1f}°, α* {side['alpha_opt']:.1f}°, "
            f"β* {side['sideslip_opt_deg']:.1f}°\n"
            f"  Tailwind    {tail['tip_distance_m']:.2f} m, θ* {tail['theta_opt']:.1f}°, α* {tail['alpha_opt']:.1f}°\n\n"
            "A single data set: no confidence interval.\n"
            "θ, α and β optimised together, pitch rate 0, 72 directions.\n"
            "In headwind and tailwind the range is almost flat in β\n"
            "(±2° change it by < 0.04 m); β* scatters about 0 there.")
    ax.text(0.0, 0.62, text, va="top", fontsize=8.5, color=INK)
    fig.suptitle(f"Optimal release with the standard model {STANDARD} against the wind direction",
                 fontsize=12, x=0.01, y=0.985, ha="left")
    fig.subplots_adjust(top=0.86, bottom=0.06, left=0.045, right=0.96, hspace=0.45, wspace=0.35)
    _save(fig, out_dir, "standard_model_polar.png")


MODEL_STYLE = {  # family colour as in javelin_aero_coefficients_all.png, line style within a family
    "best1995_a86": (FAMILY["best1995"], "-", 2.4), "best1995_n86": (FAMILY["best1995"], "--", 1.4),
    "bestbartlett1988": (FAMILY["bestbartlett1988"], "-", 1.4),
    "chowdhury2013_hart": (FAMILY["chowdhury2013"], "-", 1.4),
    "chowdhury2013_master": (FAMILY["chowdhury2013"], "--", 1.4),
    "chowdhury2013_airglider": (FAMILY["chowdhury2013"], ":", 1.6),
    "hubbard1987": ("#f2a600", "-", 1.4), "blocken2024": (FAMILY["blocken2024"], "-", 1.4),
    "gonzalez2019": ("#008a17", "-", 1.4), "meta": (INK, "-", 2.4),
}


def polar_models(out_dir):
    """Best release per wind direction for every men's model, one line each."""
    df = _read("wind_models_polar.csv")
    still = _read("wind_models_still_air.csv").set_index("model")
    # Chowdhury et al. are left out (owner's decision): scattered data, moment
    # reference point unknown; their rows stay in wind_models_polar.csv.
    models = [m for m in MODEL_STYLE if m in set(df["model"]) and not m.startswith("chowdhury")]
    df = df[df["model"].isin(models)]
    panels = [("tip_distance_m", "Range [m]"), ("theta_opt", r"Release angle $\theta^*$ [°]"),
              ("alpha_opt", r"Angle of attack $\alpha^*$ [°]"),
              ("attitude_deg", r"Attitude angle $\theta^* + \alpha^*$ [°]"),
              ("sideslip_opt_deg", r"Yaw angle $\beta^*$ [°] (+ tip towards +Z)")]
    labels = ["0°\nheadwind", "45°", "90°\nfrom\nthe left", "135°", "180°\ntailwind",
              "225°", "270°\nfrom\nthe right", "315°"]
    fig = plt.figure(figsize=(14, 10.2))
    for i, (col, title) in enumerate(panels):
        ax = fig.add_subplot(2, 3, i + 1, projection="polar")
        values = df[col].to_numpy()
        ax.set_theta_zero_location("N")
        ax.set_theta_direction(1)
        ax.set_rlim(np.floor(np.nanmin(values) - 1.0), np.ceil(np.nanmax(values) + 1.0))
        for m in models:
            g = df[df["model"] == m].sort_values("phi_deg")
            phi = np.radians(np.append(g["phi_deg"].to_numpy(), 360.0))
            v = np.append(g[col].to_numpy(), g[col].iloc[0])
            colour, ls, lw = MODEL_STYLE[m]
            label = m + (" (standard)" if m == STANDARD else " (meta-model)" if m == "meta" else "")
            ax.plot(phi, v, color=colour, ls=ls, lw=lw, label=label,
                    zorder=3 if m in (STANDARD, "meta") else 2)
        ax.set_xticks(np.radians(np.arange(0, 360, 45)))
        ax.set_xticklabels(labels, fontsize=7.5)
        ax.tick_params(axis="x", pad=11)
        ax.tick_params(axis="y", labelsize=7)
        ax.set_rlabel_position(247.5)
        ax.grid(color=GRID, lw=0.6)
        ax.set_title(title, pad=22, fontsize=10)
        if i == 0:
            handles, names = ax.get_legend_handles_labels()
    ax = fig.add_subplot(2, 3, 6)
    ax.axis("off")
    ax.legend(handles, names, loc="upper left", bbox_to_anchor=(-0.05, 1.12), frameon=False,
              fontsize=8, labelspacing=0.35)
    lines = [f"  {m:<24} {still.loc[m, 'tip_distance_m']:6.2f} m  {still.loc[m, 'theta_opt']:5.1f}°  "
             f"{still.loc[m, 'alpha_opt']:6.1f}°" for m in models]
    invalid = df[~df["valid"].astype(bool)]
    bad = [f"{m} " + ", ".join(f"{p:g}°" for p in sorted(g["phi_deg"]))
           for m, g in invalid.groupby("model")]
    text = "Still air:  range, θ*, α*\n" + "\n".join(lines)
    ax.text(-0.05, 0.36, text, va="top", fontsize=7.2, color=INK, family="DejaVu Sans Mono")
    note = (f"v₀ = {V0_FIG:g} m/s, Wind {df['v_wind'].iloc[0]:g} m/s, release height {params.RELEASE_HEIGHT:g} m; "
            "θ, α and β optimised together, pitch rate 0; all models on the PyFly men's javelin;\n"
            "without the Chowdhury models (scattered data, moment reference point unknown); "
            "0–180° computed, 180–360° mirrored.")
    if bad:
        note += "\nFlight reaches the end of the data: " + "; ".join(bad) + "."
    fig.text(0.01, 0.008, note, fontsize=7.5, color=MUTED)
    fig.suptitle("Optimal release against the wind direction for the men's javelin models (without Chowdhury)",
                 fontsize=12, x=0.01, y=0.985, ha="left")
    fig.subplots_adjust(top=0.86, bottom=0.10, left=0.045, right=0.96, hspace=0.45, wspace=0.35)
    _save(fig, out_dir, "wind_models_polar.png")


V0_FIG = 30.0


def _save(fig, out_dir, name):
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / name, dpi=DPI)
    plt.close(fig)
    print(f"  saved {out_dir / name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    out = parser.parse_args().output_dir
    coefficients(out)
    polar(out)
    polar_standard(out)
    polar_models(out)


if __name__ == "__main__":
    main()
