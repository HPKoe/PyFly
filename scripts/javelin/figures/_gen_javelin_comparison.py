"""Compare the javelins of Chowdhury et al. (2013), Best & Bartlett and the CFD
polynomials of González-Martínez et al. (2019): geometry, and drag, lift, pitching moment and centre of pressure against
the angle of attack.  Reads only the stored data (no simulation).

Usage:
    PYTHONPATH=src python scripts/javelin/figures/_gen_javelin_comparison.py [--output-dir DIR]

Outputs (default Doc/figures/):
    javelin_aero_comparison.png      forces, moment and centre of pressure at 30 m/s
    javelin_geometry_comparison.png  length, head, grip and centre of mass

All forces are shown at 30 m/s and rho = 1.2 kg/m^3:
- Best & Bartlett: F = K v^2 (K as printed).  Only K_D at 30 deg is measured;
  the drag curve of the model ``bestbartlett1988`` has an assumed shape.
- Chowdhury: averaged over 25-33 m/s; taken at 29 m/s and scaled with v^2.
- González-Martínez et al. (2019): CFD polynomials with the reference area 0.04725 m^2; the moment
  uses the centre of pressure at L/2 of the PyFly men's javelin (PyFly assumption).
The centre of pressure is the moment divided by the normal force L cos a + D sin a.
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
from pyfly.implements.javelin.segments import mens_competition_javelin, womens_competition_javelin
from pyfly.implements.tables import load

DEFAULT_OUT = Path("Doc/figures")
DPI = 200
V, RHO = 30.0, 1.2
Q = 0.5 * RHO * V**2
CHOWDHURY_SPEED = 29.0
INK, MUTED, GRID, SHADE = "#1f2328", "#59636e", "#d8dee4", "#f3f4f6"
COLOURS = {"bb_men": "#257de0", "bb_women": "#7a5af5", "best": "#59636e",
           "hart": "#f47230", "master": "#1f9e6e", "airglider": "#c2417e"}
CHOWDHURY = (("hart", "Chowdhury: Hart", "s"),
             ("master", "Chowdhury: Nordic Master 60", "^"),
             ("airglider", "Chowdhury: Nordic Airglider", "D"))
# Chowdhury et al. (2013), Table 1 [m]: length, COM, head length, head diameter [mm],
# grip start, grip length, grip diameter [mm]
CHOWDHURY_GEOMETRY = {"hart": (2.606, 1.053, 0.282, 25.0, 1.046, 0.150, 36.0),
                      "master": (2.602, 1.053, 0.265, 24.5, 1.027, 0.158, 36.0),
                      "airglider": (2.607, 1.060, 0.324, 25.5, 1.046, 0.154, 36.0)}

plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED,
                     "axes.spines.top": False, "axes.spines.right": False})


def _points(frame, name):
    d = frame[["alpha_deg", name]].dropna()
    return d["alpha_deg"].to_numpy(), d[name].to_numpy() * 1e-3 * V**2


def _centre_of_pressure_cm(alpha, lift, drag, moment):
    r = np.radians(alpha)
    normal = lift * np.cos(r) + drag * np.sin(r)
    return np.where(normal > 0, moment / np.where(normal > 0, normal, 1.0), np.nan) * 100.0


def _marker(ax, alpha, value, colour, style, label=None, **kw):
    ax.plot(alpha, value, style, color=colour, ms=kw.pop("ms", 7), mec="white", mew=1.0,
            label=label, **kw)


def aero_comparison(out_dir):
    bb = build_model("bestbartlett1988", params.DEFAULT_SHELL)
    moment = load("javelin", "bestbartlett1988_moment_Km")
    lift = load("javelin", "bestbartlett1988_lift_KL")
    ch = load("javelin", "chowdhury2013_forces_moment").set_index("alpha_deg")
    ch_scale = (V / CHOWDHURY_SPEED) ** 2

    a = np.linspace(0.0, 30.0, 200)
    bb_d = np.array([bb.drag(x) for x in a]) * Q
    bb_l = np.array([bb.lift(x) for x in a]) * Q
    bb_m = -np.array([bb.moment(x) for x in a]) * Q
    b = np.linspace(0.0, 40.0, 300)
    area = params.REFERENCE_AREA
    best_d = np.array([params.drag_coefficient_men(x) for x in b]) * Q * area
    best_l = np.array([params.lift_coefficient_men(x) for x in b]) * Q * area
    arm = params.DEFAULT_SHELL.length / 2.0 - params.DEFAULT_SHELL.com_from_tip
    best_m = arm * (best_l * np.cos(np.radians(b)) + best_d * np.sin(np.radians(b)))

    fig, axs = plt.subplots(2, 2, figsize=(11, 8.2))
    (ax_d, ax_l), (ax_m, ax_p) = axs

    def chowdhury(ax, kind):
        for j, label, mk in CHOWDHURY:
            col = f"{kind}_{j}_{'Nm' if kind == 'PM' else 'N'}"
            d = ch[col].dropna()
            ax.plot(d.index, d.to_numpy() * ch_scale, "--", color=COLOURS[j], lw=1.3, marker=mk,
                    ms=6, mec="white", mew=1.0, label=label)

    ax_d.plot(a, bb_d, color=COLOURS["bb_men"], lw=2, ls=(0, (6, 3)),
              label="Best & Bartlett 1988: Apollo Olympic (drag shape assumed)")
    _marker(ax_d, [30.0], [3.55e-3 * V**2], COLOURS["bb_men"], "o", ms=8,
            label="Best & Bartlett 1988: measured points")
    ax_d.plot(b, best_d, color=COLOURS["best"], lw=2, label="González-Martínez 2019: CFD polynomial")
    chowdhury(ax_d, "D")
    ax_d.text(35, 0.15, "above 30°:\njavelin vibrates\n(Chowdhury)", ha="center", va="bottom",
              fontsize=7.5, color=MUTED)
    ax_d.set_title("Drag", loc="left", color=INK, fontweight="bold")
    ax_d.set_ylabel("Force [N] at 30 m/s")

    ax_l.plot(a, bb_l, color=COLOURS["bb_men"], lw=2)
    _marker(ax_l, *_points(lift, "KL_men_e3"), COLOURS["bb_men"], "o")
    ax_l.plot(b, best_l, color=COLOURS["best"], lw=2)
    chowdhury(ax_l, "L")
    ax_l.set_title("Lift", loc="left", color=INK, fontweight="bold")
    ax_l.set_ylabel("Force [N] at 30 m/s")

    ax_m.plot(a, bb_m, color=COLOURS["bb_men"], lw=2)
    _marker(ax_m, *_points(moment, "Km_men_e3"), COLOURS["bb_men"], "o")
    ax_m.plot(*_points(moment, "Km_women_e3"), "-o", color=COLOURS["bb_women"], lw=2, ms=7,
              mec="white", mew=1.0, label="Best & Bartlett 1987: Apollo Aerodyne DR (women, 600 g)")
    ax_m.plot(b, best_m, color=COLOURS["best"], lw=2)
    chowdhury(ax_m, "PM")
    ax_m.set_title("Pitching moment about the centre of mass (nose-down)", loc="left", color=INK,
                   fontweight="bold")
    ax_m.set_ylabel("Moment [N m] at 30 m/s")

    keep = a >= 5.0
    ax_p.plot(a[keep], _centre_of_pressure_cm(a[keep], bb_l[keep], bb_d[keep], bb_m[keep]),
              color=COLOURS["bb_men"], lw=2)
    keep = b >= 5.0
    ax_p.plot(b[keep], _centre_of_pressure_cm(b[keep], best_l[keep], best_d[keep], best_m[keep]),
              color=COLOURS["best"], lw=2)
    for j, _, mk in CHOWDHURY:
        d = ch.loc[5:30, [f"L_{j}_N", f"D_{j}_N", f"PM_{j}_Nm"]].dropna()
        cp = _centre_of_pressure_cm(d.index.to_numpy(), *(d[c].to_numpy() for c in d.columns))
        ax_p.plot(d.index, cp, "--", color=COLOURS[j], lw=1.3, marker=mk, ms=6, mec="white",
                  mew=1.0)
        if np.nanmax(cp) > 300:
            ax_p.text(8.3, 296, f"Master 5°: {np.nanmax(cp):.0f} cm (off scale)",
                      fontsize=7.5, color=MUTED, va="top")
    ax_p.axhline(25.5, color=COLOURS["bb_men"], lw=0.8, ls=":")
    ax_p.text(30.5, 22, "25.5 cm (Bartlett & Best)", va="top", fontsize=8, color=MUTED)
    ax_p.set_title("Centre of pressure behind the CM  (M / normal force)", loc="left",
                   color=INK, fontweight="bold")
    ax_p.set_ylabel("Distance [cm]")
    ax_p.set_ylim(0, 300)

    for ax in axs.flat:
        ax.set_xlim(0, 40)
        ax.set_xlabel("Angle of attack α [°]")
        ax.grid(color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.axvspan(30, 40, color=SHADE, zorder=0)
    handles, labels = ax_d.get_legend_handles_labels()
    for h, lab in zip(*ax_m.get_legend_handles_labels()):
        if lab not in labels:
            handles.append(h); labels.append(lab)
    fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False, fontsize=8,
               bbox_to_anchor=(0.5, -0.005))
    fig.suptitle("Wind-tunnel data of the javelins at 30 m/s, ρ = 1.2 kg/m³", x=0.06, ha="left",
                 fontsize=12, fontweight="bold", color=INK)
    fig.text(0.06, 0.925,
             "Chowdhury 2013: averaged over 25–33 m/s, converted to 30 m/s (with v² from 29 m/s), "
             "moment reference point not given.\n"
             "González-Martínez 2019: polynomials, centre of pressure assumed at L/2 in PyFly.", fontsize=8, color=MUTED)
    fig.tight_layout(rect=(0, 0.075, 1, 0.91))
    _save(fig, out_dir, "javelin_aero_comparison.png")


def geometry_comparison(out_dir):
    men = JavelinHollowShell(mens_competition_javelin())
    women = JavelinHollowShell(womens_competition_javelin())
    rows = [(label, *CHOWDHURY_GEOMETRY[j], COLOURS[j]) for j, label, _ in CHOWDHURY]
    # PyFly shells (segments.py): head = steel tip (first segment), grip = cord layer (last)
    def shell_row(name, shell, colour):
        tip, grip = shell.segments[0], shell.segments[-1]
        return (name, shell.length, shell.com_from_tip, tip.length, 2000 * tip.r_end,
                grip.position, grip.length, 2000 * grip.r_start, colour)
    rows += [shell_row("PyFly men's javelin (for Best & Bartlett,\nGonzález-Martínez 2019; Apollo dimensions\nnot published)",
                       men, COLOURS["bb_men"]),
             shell_row("PyFly women's javelin (for Aerodyne DR)", women, COLOURS["bb_women"])]

    fig, ax = plt.subplots(figsize=(11, 4.4))
    for y, (name, length, com, head, _hd, grip0, grip, _gd, col) in enumerate(rows[::-1]):
        ax.plot([0, length], [y, y], color=col, lw=3, solid_capstyle="round")
        ax.plot([0, head], [y, y], color=INK, lw=6, solid_capstyle="butt")
        ax.add_patch(plt.Rectangle((grip0, y - 0.17), grip, 0.34, color=col, alpha=0.35, lw=0))
        ax.plot([com], [y], "v", color=INK, ms=9, mec="white", mew=1.0)
        ax.text(com, y + 0.25, f"CM {com * 1000:.0f}", ha="center", fontsize=7.5, color=INK)
        ax.text(length + 0.03, y, f"{length * 1000:.0f} mm", va="center", fontsize=8, color=MUTED)
        ax.text(-0.04, y, name, ha="right", va="center", fontsize=8.5, color=INK)
        if name.startswith("PyFly men"):
            ax.annotate("", xy=(com + 0.255, y - 0.32), xytext=(com, y - 0.32),
                        arrowprops=dict(arrowstyle="->", color=COLOURS["bb_men"], lw=1.2))
            ax.text(com + 0.27, y - 0.32, "Centre of pressure Apollo Olympic: 25.5 cm behind CM",
                    va="center", fontsize=7.5, color=COLOURS["bb_men"])
    ax.axvspan(0.90, 1.06, color=SHADE, zorder=0)
    ax.text(0.98, len(rows) - 0.45, "Rule range CM men\n0.90–1.06 m", ha="center",
            fontsize=7.5, color=MUTED)
    ax.set_xlim(-0.05, 2.9)
    ax.set_ylim(-0.6, len(rows) - 0.2)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("Distance from the tip [m]   (black: head, shaded: grip, ▼: centre of mass)")
    ax.set_title("Geometry of the javelins", loc="left", fontweight="bold", color=INK)
    fig.tight_layout()
    fig.subplots_adjust(left=0.29)
    _save(fig, out_dir, "javelin_geometry_comparison.png")


def _save(fig, out_dir, name):
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / name
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
    print(f"  saved {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    out = parser.parse_args().output_dir
    aero_comparison(out)
    geometry_comparison(out)


if __name__ == "__main__":
    main()
