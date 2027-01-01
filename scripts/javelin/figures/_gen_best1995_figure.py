"""Figure of the release optimisation of Best et al. (1995) repeated with PyFly.
Reads only results/javelin/best1995_reproduction.csv and data/best1995_optima.csv.

Usage:
    PYTHONPATH=src python scripts/javelin/figures/_gen_best1995_figure.py [--output-dir DIR]

Output (default Doc/figures/):
    best1995_reproduction.png   best range, release angle, angle of attack and pitch
                                rate against the nominal release speed, PyFly (lines)
                                and Best et al. (1995, Figs. 9-12, markers)
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from pyfly.implements.tables import load

RESULTS = Path("results/javelin/best1995_reproduction.csv")
DEFAULT_OUT = Path("Doc/figures")
DPI = 200
INK, MUTED, GRID = "#1f2328", "#59636e", "#d8dee4"
JAVELINS = {  # model: (label, colour, marker)
    "best1995_a86": ("A86, men (standard)", "#00a383", "o"),
    "best1995_n86": ("N86, men", "#257de0", "s"),
    "best1995_a91": ("A91, women (standard)", "#e0662a", "D"),
    "best1995_a90": ("A90, women", "#8e5bd6", "^"),
}
PANELS = [("range_m", "Best range [m]"), ("theta_deg", r"Release angle $\theta^*$ [°]"),
          ("alpha_deg", r"Angle of attack $\alpha^*$ [°]"),
          ("pitch_rate_deg_s", r"Pitch rate $q^*$ [°/s] (+ nose rising)")]

plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False})


def figure(out_dir):
    df = pd.read_csv(RESULTS, comment="#")
    best = load("javelin", "best1995_optima")
    fig, axes = plt.subplots(2, 2, figsize=(10, 7.4))
    for ax, (col, label) in zip(axes.flat, PANELS):
        for model, (name, colour, marker) in JAVELINS.items():
            opt = df[(df["model"] == model) & df["pitch_rate_optimised"]].sort_values("v_n")
            ax.plot(opt["v_n"], opt[col], color=colour, lw=1.8, marker=".", ms=5,
                    label=f"{name}: PyFly")
            if col != "pitch_rate_deg_s":
                fixed = df[(df["model"] == model) & ~df["pitch_rate_optimised"]].sort_values("v_n")
                ax.plot(fixed["v_n"], fixed[col], color=colour, lw=1, ls=":", alpha=0.9)
            b = best[best["model"] == model].dropna(subset=[col])
            if col == "theta_deg":
                for amb, face in ((False, colour), (True, "white")):
                    s = b[b["theta_ambiguous"] == amb]
                    ax.plot(s["v_n"], s[col], ls="none", marker=marker, ms=8, mfc=face,
                            mec=colour, mew=1.6)
            else:
                ax.plot(b["v_n"], b[col], ls="none", marker=marker, ms=8, mfc=colour,
                        mec="white", mew=1.2, label=f"{name}: Best et al. 1995")
        if col in ("alpha_deg", "pitch_rate_deg_s"):
            ax.axhline(0.0, color=MUTED, lw=0.8)
        ax.set_title(label, loc="left", fontsize=10)
        ax.grid(color=GRID, lw=0.6)
        ax.set_xticks(range(23, 33))
    for ax in axes[1]:
        ax.set_xlabel("Nominal release speed $V_N$ [m/s]")
    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False, fontsize=8,
               bbox_to_anchor=(0.5, 0.955))
    fig.suptitle("Optimal release of Best et al. (1995) repeated with PyFly", x=0.02,
                 ha="left", fontsize=12, fontweight="bold")
    fig.text(0.02, 0.012,
             "Conditions of Best et al.: release height 1.8 m, still air, V = V_N − 0.13·(θ − 35°); "
             "θ, α and pitch rate optimised (solid, points every 1 m/s); dotted: pitch rate 0.\n"
             "Markers: read from their Figs. 9–12 (±0.3–0.5°, ±1–1.5 °/s, ±1 m); open markers: line "
             "style of A86/A90 in Fig. 11 uncertain.\n"
             "Men's javelins on the PyFly men's shell, women's on the women's shell.",
             fontsize=7.5, color=MUTED)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.84, bottom=0.13, hspace=0.32, wspace=0.2)
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / "best1995_reproduction.png", dpi=DPI)
    plt.close(fig)
    print(f"  saved {out_dir / 'best1995_reproduction.png'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    figure(parser.parse_args().output_dir)


if __name__ == "__main__":
    main()
