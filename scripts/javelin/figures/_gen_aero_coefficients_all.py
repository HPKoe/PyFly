"""Drag, lift and pitching-moment coefficients of every javelin data set against
the angle of attack, men and women side by side.  Reads only the stored data
and the model definitions (no simulation).

Usage:
    PYTHONPATH=src python scripts/javelin/figures/_gen_aero_coefficients_all.py [--output-dir DIR]

Output (default Doc/figures/):
    javelin_aero_coefficients_all.png

All data sets are put on one reference so that they can be compared:
    C_D = D / (q A),  C_L = L / (q A),  C_M = M / (q A l)
with the planform area A and the length l of the PyFly shell (men 0.0626 m^2,
2.62 m; women: the women's shell).  M is taken about the centre of mass,
positive nose-up; negative values turn the nose down (restoring).

- Registered models (``models.build_model``) are evaluated on the shell over
  their range of validity; dimensional data are thereby carried to the shell
  as in the simulation.
- Best et al. (1995): quadratic fits of K = F/V^2 (Table 2), not yet a model
  (TODO L13); C = 2 K / (rho A) with rho = 1.225 (assumed, data reduced to
  standard conditions); moment about each javelin's own centre of mass.
- Chiu (2009): crossflow model after Soong (1982), C_df = 0.003 on the surface
  S_f, C_dp = 1.2 on the lateral area S_p; no moment data (Terauds 1985 CP
  curves only as a figure).  A model, not a measurement.
"""

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from pyfly.implements.javelin import params
from pyfly.implements.javelin.hollow_shell import JavelinHollowShell
from pyfly.implements.javelin.models import build_model
from pyfly.implements.javelin.segments import womens_competition_javelin

DEFAULT_OUT = Path("Doc/figures")
DPI = 200
ALPHA_MAX = 45.0
INK, MUTED, GRID = "#1f2328", "#59636e", "#d8dee4"
# Categorical slots in fixed order (reference palette, light mode); the colour
# follows the data family, the line style the javelin within it.
FAMILY = {"bestbartlett1988": "#257de0", "chowdhury2013": "#f47230", "best1995": "#00b894",
          "hubbard1987": "#f2a600", "blocken2024": "#ee7fac", "gonzalez2019": "#008a17",
          "chiu2009": "#6a4ce2", "seo2023": "#ec4647"}

# Chiu (2009): surface S_f and lateral area S_p [m^2] (after Soong 1982).
CHIU = {"men": (0.16016, 0.04738), "women": (0.14391, 0.04581)}
CHIU_CDF, CHIU_CDP = 0.003, 1.2

plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False})


def _from_model(name, shell):
    """C_D, C_L, C_M of a registered model on ``shell`` over its valid range."""
    m = build_model(name, shell)
    hi = min(m.valid_deg[1], ALPHA_MAX)
    a = np.linspace(max(m.valid_deg[0], 0.0), hi, 301)
    drag = np.array([m.drag(x) for x in a]) * m.area
    lift = np.array([m.lift(x) for x in a]) * m.area
    r = np.radians(a)
    moment = np.zeros_like(a)
    if m.moment is not None:
        moment += np.array([m.moment(x) for x in a]) * m.area * m.length
    if m.cp_offset is not None:
        moment += m.cp_offset * (lift * np.cos(r) + drag * np.sin(r))
    ref, length = shell.planform_area, shell.length
    return a, drag / ref, lift / ref, moment / (ref * length)


def _from_chiu(sex, shell):
    s_f, s_p = CHIU[sex]
    a = np.linspace(0.0, ALPHA_MAX, 301)
    c, s = np.cos(np.radians(a)), np.sin(np.radians(a))
    friction, pressure = CHIU_CDF * s_f * c**2, CHIU_CDP * s_p * s**2
    drag = friction * c + pressure * s
    lift = pressure * c - friction * s
    return a, drag / shell.planform_area, lift / shell.planform_area, None


def data_sets(men, women):
    """(column, family, label, line style, curves)."""
    sets = [
        (0, "bestbartlett1988", "bestbartlett1988 (Best & Bartlett 1988a)", "-",
         _from_model("bestbartlett1988", men)),
        (0, "best1995", "best1995_a86 (standard; Apollo Gold)", "-", _from_model("best1995_a86", men)),
        (0, "best1995", "best1995_n86 (Nemeth, banned)", "--", _from_model("best1995_n86", men)),
        (0, "chowdhury2013", "chowdhury2013_hart", "-", _from_model("chowdhury2013_hart", men)),
        (0, "chowdhury2013", "chowdhury2013_master", "--", _from_model("chowdhury2013_master", men)),
        (0, "chowdhury2013", "chowdhury2013_airglider", ":", _from_model("chowdhury2013_airglider", men)),
        (0, "hubbard1987", "hubbard1987 (Terauds forces, estimated moment)", "-",
         _from_model("hubbard1987", men)),
        (0, "blocken2024", "blocken2024 (moment = hubbard1987)", "-", _from_model("blocken2024", men)),
        (0, "gonzalez2019", "gonzalez2019 (CFD, centre of pressure at L/2)", "-", _from_model("gonzalez2019", men)),
        (0, "gonzalez2019", "gonzalez2019_cfd (CFD moment, Fig. 13)", ":", _from_model("gonzalez2019_cfd", men)),
        (0, "chiu2009", "Chiu 2009 / Soong 1982 (crossflow model, no moment)", "-",
         _from_chiu("men", men)),
        (1, "best1995", "best1995_a91 (standard women; Apollo Gold)", "-", _from_model("best1995_a91", women)),
        (1, "best1995", "best1995_a90 (Apollo Laser, before 1991)", "--", _from_model("best1995_a90", women)),
        (1, "seo2023", "seo2023_women (magnetic suspension)", "-", _from_model("seo2023_women", women)),
        (1, "gonzalez2019", "gonzalez2019_women (CFD, centre of pressure at L/2)", "-",
         _from_model("gonzalez2019_women", women)),
        (1, "chiu2009", "Chiu 2009 / Soong 1982 (crossflow model, no moment)", "-",
         _from_chiu("women", women)),
    ]
    return sets


def figure(out_dir):
    men = params.DEFAULT_SHELL
    women = JavelinHollowShell(womens_competition_javelin())
    fig, axs = plt.subplots(3, 2, figsize=(12, 11.5), sharex=True)
    titles = (f"Men (reference: PyFly shaft, A = {men.planform_area:.4f} m², l = {men.length:.2f} m)",
              f"Women (reference: PyFly shaft, A = {women.planform_area:.4f} m², l = {women.length:.2f} m)")
    ylabels = ("Drag coefficient $C_D$", "Lift coefficient $C_L$",
               "Moment coefficient $C_M$ about the centre of mass\n(+ nose up, − nose down)")
    for col, family, label, style, (a, cd, cl, cm) in data_sets(men, women):
        colour = FAMILY[family]
        kw = dict(color=colour, ls=style, lw=2.0, solid_capstyle="round", dash_capstyle="round")
        axs[0, col].plot(a, cd, label=label, **kw)
        axs[1, col].plot(a, cl, **kw)
        if cm is not None:
            axs[2, col].plot(a, cm, **kw)
    for col in range(2):
        axs[0, col].set_title(titles[col], fontsize=10, loc="left", color=INK)
        axs[2, col].axhline(0.0, color=MUTED, lw=0.8)
        axs[2, col].set_xlabel("Angle of attack α [°]")
        for row in range(3):
            ax = axs[row, col]
            ax.grid(True, color=GRID, lw=0.6)
            ax.set_xlim(0.0, ALPHA_MAX)
            ax.set_ylabel(ylabels[row])
        axs[0, col].legend(fontsize=7.2, frameon=False, loc="upper left")
    for row in range(2):        # moment row per column: Chowdhury would flatten the women's curves
        lo = min(axs[row, 0].get_ylim()[0], axs[row, 1].get_ylim()[0])
        hi = max(axs[row, 0].get_ylim()[1], axs[row, 1].get_ylim()[1])
        for col in range(2):
            axs[row, col].set_ylim(lo, hi)
    fig.suptitle("Aerodynamic coefficients of all javelin data sets against the angle of attack",
                 fontsize=12, x=0.01, ha="left", color=INK)
    fig.text(0.01, 0.005,
             "Curves only within the valid range of the data (bestbartlett1988 and chowdhury2013 up to 30°, "
             "Best 1995 men up to 33°, seo2023 up to 18°; gonzalez2019 and Chiu extend to 90°).\n"
             "Best 1995: ρ = 1.225 kg/m³ assumed. "
             "Chiu 2009: crossflow model, not a measurement.",
             fontsize=7.5, color=MUTED, wrap=True)
    fig.tight_layout(rect=(0, 0.035, 1, 0.97))
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "javelin_aero_coefficients_all.png"
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    print(f"  saved {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    figure(parser.parse_args().output_dir)


if __name__ == "__main__":
    main()
