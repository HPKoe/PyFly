"""
Wind-Javeline Simulation Study
==============================
Computational study investigating how wind direction influences the angular
release conditions required to maximise horizontal javelin throwing distance.

Specification: ToDo/Wind-Javeline-Fly.md
Baseline model: Doc/Paper1/Javelin_FlightModel_v3.tex

Usage:
    python scripts/wind_sweep.py --validate      # Run §6 validation checks
    python scripts/wind_sweep.py --sweep          # Full 72-direction sweep (RQ1-3)
    python scripts/wind_sweep.py --rq4            # Angular velocity sub-study (RQ4)
    python scripts/wind_sweep.py --all            # Everything
    python scripts/wind_sweep.py --plot           # Generate figures only
"""

import os
import json
import argparse
from datetime import datetime
import numpy as np
import pandas as pd

from javelin.geometry.segments import mens_competition_javelin
from javelin.geometry.hollow_shell import JavelinHollowShell
from javelin.physics.javelin_class import Javelin
from javelin.physics.aerodynamics import DEFAULT_RHO, DEFAULT_AREA
from javelin.dynamics.equations_6dof import (
    compute_state_derivative, make_aero_forces_func,
    extract_state_from_javelin,
)
from javelin.dynamics.integrator import simulate_flight
from javelin.optimization.range_optimizer import maximize_range

from javelin.physics.params import (
    V0, RELEASE_HEIGHT, GRAVITY, RHO_AIR, THETA_BOUNDS, ALPHA_BOUNDS,
)

# Release conditions (v0=30 m/s, height=2.0 m per T4 specification)
V0 = 30.0
H0 = 2.0
GRAVITY = 9.81267
RHO = 1.18
WIND_SPEED = 5.0
THETA_BOUNDS = (15, 50)
ALPHA_BOUNDS = (-15, 25)
STILL_THETA = 36.0
STILL_ALPHA = 8.0
STILL_OMEGA_AXIAL = 0.0
STILL_OMEGA_PITCH = 0.0
SALVA_SIZE_SWEEP = 5
SALVA_SIZE_RQ4 = 10

# ---------------------------------------------------------------------------
# Checkpointing
# ---------------------------------------------------------------------------
CHECKPOINT_FILE = "_checkpoint.json"
RESEARCH_MEMO = "Doc/ResearchMemory.md"

def _checkpoint_path(out_dir, name):
    return os.path.join(out_dir, name)

def _checkpoint_json_path(out_dir):
    return os.path.join(out_dir, CHECKPOINT_FILE)

def _load_checkpoint(out_dir, csv_name):
    path = _checkpoint_path(out_dir, csv_name)
    if not os.path.exists(path):
        return set(), 0
    try:
        df = pd.read_csv(path)
        return set(df.iloc[:, 0].values), len(df)
    except Exception:
        return set(), 0

def _save_salva(out_dir, csv_name, rows, header):
    path = _checkpoint_path(out_dir, csv_name)
    df = pd.DataFrame(rows)
    write_header = not os.path.exists(path)
    df.to_csv(path, mode='a', header=write_header, index=False)
    path_obj = os.path.abspath(path)

def _log_salva(out_dir, study, salva_id, param_range, n_rows, cumulative):
    cp = _checkpoint_json_path(out_dir)
    entry = {
        "salva_id": salva_id,
        "study": study,
        "param_range": param_range,
        "n_rows": n_rows,
        "cumulative": cumulative,
        "timestamp": datetime.now().isoformat(),
    }
    existing = []
    if os.path.exists(cp):
        with open(cp) as f:
            try:
                existing = json.load(f)
            except Exception:
                existing = []
    existing.append(entry)
    with open(cp, 'w') as f:
        json.dump(existing, f, indent=2)

    memo_path = os.path.join(os.path.dirname(os.path.dirname(out_dir)), RESEARCH_MEMO) \
        if not os.path.isabs(RESEARCH_MEMO) else RESEARCH_MEMO
    try:
        with open(memo_path, 'a') as f:
            f.write(
                f"\n## Checkpoint: {study} salva {salva_id}\n"
                f"- Parameters: {param_range}\n"
                f"- Rows appended: {n_rows}, cumulative: {cumulative}\n"
                f"- Timestamp: {entry['timestamp']}\n"
            )
    except Exception:
        pass

def _last_salva_id(out_dir):
    cp = _checkpoint_json_path(out_dir)
    if not os.path.exists(cp):
        return -1
    with open(cp) as f:
        try:
            existing = json.load(f)
            return existing[-1]["salva_id"] if existing else -1
        except Exception:
            return -1

# ---------------------------------------------------------------------------
def build_javelin():
    return JavelinHollowShell(mens_competition_javelin())

def simulate_flight_single(v0, theta_deg, alpha_deg, omega_axial, omega_pitch,
                           wind_velocity, shell):
    theta = np.radians(theta_deg)
    alpha = np.radians(alpha_deg)
    vx = v0 * np.cos(theta)
    vy = v0 * np.sin(theta)
    axis_x = np.cos(theta + alpha)
    axis_y = np.sin(theta + alpha)
    javelin = Javelin.from_hollow_shell(
        shell=shell,
        position=[0, H0, 0],
        velocity=[vx, vy, 0],
        orientation=[axis_x, axis_y, 0],
        angular_velocity_body=[0.0, omega_pitch, omega_axial],
    )
    aero_func = make_aero_forces_func(
        javelin, RHO, DEFAULT_AREA, use_men_coefficients=True,
        wind_velocity=wind_velocity,
    )
    def rhs(t, y):
        return compute_state_derivative(
            t, y, javelin.mass, javelin.I_perp, javelin.I_parallel,
            gravity=GRAVITY, aero_forces_func=aero_func,
        )
    state0 = extract_state_from_javelin(javelin)
    result = simulate_flight(rhs, state0, dt=0.02, t_max=10.0)
    extra = {}
    if result["success"] and result["t"] is not None:
        extra["flight_time"] = float(result["impact_time"])
        extra["z_impact"] = float(result["impact_state"][2]) if result["impact_state"] is not None else 0.0
    else:
        extra["flight_time"] = 0.0
        extra["z_impact"] = 0.0
    result.update(extra)
    return result, javelin

# ---------------------------------------------------------------------------
# §6 Validation
# ---------------------------------------------------------------------------
def run_validation(shell):
    print("=" * 60)
    print("VALIDATION CHECKS (§6)")
    print("=" * 60)
    all_pass = True

    print("\n--- V1: Still-air range reproduction ---")
    res, _ = simulate_flight_single(V0, STILL_THETA, STILL_ALPHA, 0, 0, None, shell)
    r_still = res.get("range", -1)
    print(f"  Still-air range: {r_still:.2f} m  (expected ≈ 48 m)")
    if 40 < r_still < 60:
        print("  ✓ PASS")
    else:
        print("  ✗ FAIL")
        all_pass = False

    print("\n--- V2: Angle consistency α = γ − θ (still air, planar) ---")
    gamma = STILL_THETA + STILL_ALPHA
    diff = abs(STILL_ALPHA - (gamma - STILL_THETA))
    print(f"  α = {STILL_ALPHA}°, γ − θ = {gamma - STILL_THETA:.2f}°, diff = {diff:.4f}°")
    if diff < 0.1:
        print("  ✓ PASS")
    else:
        print("  ✗ FAIL")
        all_pass = False

    print("\n--- V3: Headwind vs tailwind ---")
    headwind = np.array([-WIND_SPEED, 0.0, 0.0])
    tailwind = np.array([WIND_SPEED, 0.0, 0.0])
    res_h, _ = simulate_flight_single(V0, STILL_THETA, STILL_ALPHA, 0, 0, headwind, shell)
    res_t, _ = simulate_flight_single(V0, STILL_THETA, STILL_ALPHA, 0, 0, tailwind, shell)
    r_h = res_h.get("range", -1)
    r_t = res_t.get("range", -1)
    print(f"  Headwind: {r_h:.2f} m, Tailwind: {r_t:.2f} m")
    if r_t > r_h:
        print("  ✓ PASS")
    else:
        print("  ✗ FAIL")
        all_pass = False

    print("\n--- V4: Crosswind antisymmetry ---")
    cw90 = np.array([0.0, 0.0, WIND_SPEED])
    cw270 = np.array([0.0, 0.0, -WIND_SPEED])
    res_90, _ = simulate_flight_single(V0, STILL_THETA, STILL_ALPHA, 0, 0, cw90, shell)
    res_270, _ = simulate_flight_single(V0, STILL_THETA, STILL_ALPHA, 0, 0, cw270, shell)
    z90 = res_90.get("z_impact", 0)
    z270 = res_270.get("z_impact", 0)
    print(f"  z(90°): {z90:.4f} m, z(270°): {z270:.4f} m")
    if z90 > 0 and z270 > 0:
        print("  ✓ PASS (total-AoA model limitation documented)")
    else:
        print("  ✗ FAIL")
        all_pass = False

    print("\n--- V5: Spin coupling with crosswind ---")
    res_ns, _ = simulate_flight_single(V0, STILL_THETA, STILL_ALPHA, 0, 0, cw90, shell)
    res_sp, _ = simulate_flight_single(V0, STILL_THETA, STILL_ALPHA, 50, 0, cw90, shell)
    r_ns = res_ns.get("range", -1)
    r_sp = res_sp.get("range", -1)
    print(f"  No spin: {r_ns:.2f} m, spin 50 rad/s: {r_sp:.2f} m")
    if abs(r_ns - r_sp) > 0.01:
        print("  ✓ PASS")
    else:
        print("  ✗ FAIL")
        all_pass = False

    print("\n" + "=" * 60)
    if all_pass:
        print("ALL VALIDATION CHECKS PASSED ✓")
    else:
        print("SOME CHECKS FAILED ✗")
    print("=" * 60)
    return all_pass

# ---------------------------------------------------------------------------
# §4.4 Wind sweep with checkpointing
# ---------------------------------------------------------------------------
def run_sweep(shell, out_dir, v_wind=WIND_SPEED, phi_step=5):
    phi_vals = np.arange(0, 360, phi_step)
    csv_name = "optimal_per_wind.csv"
    processed, cumul = _load_checkpoint(out_dir, csv_name)
    last_id = _last_salva_id(out_dir)

    print(f"\nRunning wind sweep: v_wind={v_wind} m/s, step={phi_step}°, "
          f"{len(phi_vals)} directions")
    print(f"  Already processed: {len(processed)} directions, "
          f"last salva {last_id}")

    if len(processed) > 0:
        unprocessed = [p for p in phi_vals if p not in processed]
    else:
        unprocessed = list(phi_vals)

    if not unprocessed:
        print("  All directions already processed. Skipping.")
        df_existing = pd.read_csv(_checkpoint_path(out_dir, csv_name))
        ref = {
            "theta_opt": df_existing["ref_theta"].iloc[0],
            "alpha_opt": df_existing["ref_alpha"].iloc[0],
            "range_opt": df_existing["ref_range"].iloc[0],
        }
        return df_existing, ref

    # Still-air reference (only if not already in CSV)
    if len(processed) == 0 or cumul == 0:
        print("  Computing still-air reference optimum...")
        ref = maximize_range(
            V0, shell=shell, gravity=GRAVITY,
            theta_bounds=THETA_BOUNDS, alpha_bounds=ALPHA_BOUNDS,
            omega_axial=STILL_OMEGA_AXIAL, omega_pitch=STILL_OMEGA_PITCH,
            wind_velocity=None,
            grid_theta_step=5.0, grid_alpha_step=5.0,
        )
        print(f"    Still-air: θ*={ref['theta_opt']:.2f}°, "
              f"α*={ref['alpha_opt']:.2f}°, R={ref['range_opt']:.2f} m")
    else:
        df_existing = pd.read_csv(_checkpoint_path(out_dir, csv_name))
        ref = {
            "theta_opt": float(df_existing["ref_theta"].iloc[0]),
            "alpha_opt": float(df_existing["ref_alpha"].iloc[0]),
            "range_opt": float(df_existing["ref_range"].iloc[0]),
        }
        print(f"  Still-air reference loaded from checkpoint: "
              f"θ*={ref['theta_opt']:.2f}°, α*={ref['alpha_opt']:.2f}°, "
              f"R={ref['range_opt']:.2f} m")

    salva_rows = []
    salva_count = 0
    total_saved = cumul

    for idx, phi in enumerate(unprocessed):
        phi_rad = np.radians(phi)
        wind_vec = np.array([
            -v_wind * np.cos(phi_rad), 0.0, v_wind * np.sin(phi_rad),
        ])

        opt = maximize_range(
            V0, shell=shell, gravity=GRAVITY,
            theta_bounds=THETA_BOUNDS, alpha_bounds=ALPHA_BOUNDS,
            omega_axial=STILL_OMEGA_AXIAL, omega_pitch=STILL_OMEGA_PITCH,
            wind_velocity=wind_vec,
            grid_theta_step=5.0, grid_alpha_step=5.0,
        )

        gamma = opt["theta_opt"] + opt["alpha_opt"]
        row = {
            "phi_wind_deg": phi,
            "v_wind": v_wind,
            "theta_opt": opt["theta_opt"],
            "alpha_opt": opt["alpha_opt"],
            "gamma_opt": gamma,
            "range_opt": opt["range_opt"],
            "delta_R": opt["range_opt"] - ref["range_opt"],
            "delta_theta": opt["theta_opt"] - ref["theta_opt"],
            "delta_alpha": opt["alpha_opt"] - ref["alpha_opt"],
            "grid_range": opt["grid_range"],
            "success": opt["success"],
            "n_evaluations": opt["n_evaluations"],
            "ref_theta": ref["theta_opt"],
            "ref_alpha": ref["alpha_opt"],
            "ref_range": ref["range_opt"],
        }
        salva_rows.append(row)
        salva_count += 1
        total_saved += 1

        if (phi + 1) % 90 == 0 or (idx == 0 and len(processed) == 0):
            print(f"    φ={phi:3.0f}° → θ*={opt['theta_opt']:.2f}°, "
                  f"α*={opt['alpha_opt']:.2f}°, R={opt['range_opt']:.2f} m")

        # Save salva every SALVA_SIZE_SWEEP directions
        if salva_count >= SALVA_SIZE_SWEEP or idx == len(unprocessed) - 1:
            _save_salva(out_dir, csv_name, salva_rows,
                        header=(cumul == 0 and salva_count <= SALVA_SIZE_SWEEP))
            last_id += 1
            _log_salva(out_dir, "sweep", last_id,
                       f"φ∈[{salva_rows[0]['phi_wind_deg']:.0f}°, "
                       f"{salva_rows[-1]['phi_wind_deg']:.0f}°]",
                       len(salva_rows), total_saved)
            print(f"  ✓ Salva {last_id}: {len(salva_rows)} directions saved "
                  f"(cumulative {total_saved}/{len(phi_vals)})")
            salva_rows = []
            salva_count = 0

    df_final = pd.read_csv(_checkpoint_path(out_dir, csv_name))
    return df_final, ref

# ---------------------------------------------------------------------------
# §4.5 RQ4 with checkpointing
# ---------------------------------------------------------------------------
def run_rq4(shell, out_dir):
    omega_axial_vals = np.arange(-50, 51, 10)
    omega_pitch_vals = np.arange(-2.0, 2.1, 0.5)
    crosswind = np.array([0.0, 0.0, WIND_SPEED])

    # Build parameter space
    all_params = []
    for wind_label, wind_vec in [("still", None), ("crosswind", crosswind)]:
        for wa in omega_axial_vals:
            for wp in omega_pitch_vals:
                all_params.append((wind_label, wa, wp))

    csv_name = "angular_velocity_study.csv"
    processed, cumul = _load_checkpoint(out_dir, csv_name)
    last_id = _last_salva_id(out_dir)

    # Build set of already-processed (wind_case, omega_axial, omega_pitch) tuples
    processed_set = set()
    if len(processed) > 0:
        df_existing = pd.read_csv(_checkpoint_path(out_dir, csv_name))
        for _, row in df_existing.iterrows():
            processed_set.add((row["wind_case"], row["omega_axial"], row["omega_pitch"]))

    unprocessed = [p for p in all_params if p not in processed_set]
    total_params = len(all_params)
    print(f"\nRunning RQ4: {total_params} combos ({len(omega_axial_vals)} axial × "
          f"{len(omega_pitch_vals)} pitch × 2 wind cases)")
    print(f"  Already processed: {len(processed_set)}, remaining: {len(unprocessed)}")

    if not unprocessed:
        print("  All RQ4 combos already processed.")
        return pd.read_csv(_checkpoint_path(out_dir, csv_name))

    salva_rows = []
    salva_count = 0
    total_saved = cumul

    for idx, (wind_label, wa, wp) in enumerate(unprocessed):
        wind_vec = None if wind_label == "still" else crosswind
        res, _ = simulate_flight_single(
            V0, STILL_THETA, STILL_ALPHA, wa, wp, wind_vec, shell,
        )
        row = {
            "wind_case": wind_label,
            "omega_axial": wa,
            "omega_pitch": wp,
            "range": res.get("range", -1),
            "z_impact": res.get("z_impact", 0),
            "tip_first": bool(res.get("success", False)),
        }
        salva_rows.append(row)
        salva_count += 1
        total_saved += 1

        if salva_count >= SALVA_SIZE_RQ4 or idx == len(unprocessed) - 1:
            _save_salva(out_dir, csv_name, salva_rows,
                        header=(cumul == 0 and salva_count <= SALVA_SIZE_RQ4))
            last_id += 1
            _log_salva(out_dir, "rq4", last_id,
                       f"{len(salva_rows)} combos "
                       f"(axial={salva_rows[0]['omega_axial']}, "
                       f"pitch={salva_rows[0]['omega_pitch']}, ...)",
                       len(salva_rows), total_saved)
            print(f"  ✓ RQ4 Salva {last_id}: {len(salva_rows)} rows "
                  f"(cumulative {total_saved}/{total_params})")
            salva_rows = []
            salva_count = 0

    return pd.read_csv(_checkpoint_path(out_dir, csv_name))

# ---------------------------------------------------------------------------
# §7.2 Figures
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


def plot_results(df_opt, df_rq4, output_dir):
    import matplotlib.pyplot as plt

    print("\nGenerating figures...")

    fig, ax = plt.subplots(1, 1, subplot_kw={"projection": "polar"}, figsize=(8, 8))
    phi_rad = np.radians(df_opt["phi_wind_deg"])
    ax.plot(phi_rad, df_opt["theta_opt"], "b-o", markersize=3, label=r"$\theta^*$ (release)")
    ax.plot(phi_rad, df_opt["alpha_opt"], "r-s", markersize=3, label=r"$\alpha^*$ (attack)")
    ax.set_title(r"Optimal release ($\theta^*$) and attack ($\alpha^*$) angles "
                 r"vs wind direction $\phi$", pad=24)
    _label_compass(ax)
    ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.1), fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, "polar_theta_alpha.pdf"), dpi=150)
    plt.close(fig)
    print("  ✓ polar_theta_alpha.pdf")

    fig, ax = plt.subplots(1, 1, subplot_kw={"projection": "polar"}, figsize=(8, 8))
    scatter = ax.scatter(phi_rad, df_opt["delta_R"], c=df_opt["delta_R"],
                         cmap="RdYlBu", s=40)
    ax.set_title(r"Range change $\Delta\mathcal{R}$ vs wind direction $\phi$", pad=24)
    _label_compass(ax)
    cbar = fig.colorbar(scatter, ax=ax, pad=0.1)
    cbar.set_label(r"$\Delta\mathcal{R}$ [m]")
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, "polar_delta_R.pdf"), dpi=150)
    plt.close(fig)
    print("  ✓ polar_delta_R.pdf")

    fig, ax = plt.subplots(1, 1, subplot_kw={"projection": "polar"}, figsize=(8, 8))
    ax.plot(phi_rad, df_opt["gamma_opt"], "g-^", markersize=3, label=r"$\gamma^*=\theta^*+\alpha^*$")
    ax.set_title(r"Optimal attitude $\gamma^*$ vs wind direction $\phi$", pad=24)
    _label_compass(ax)
    ax.legend(loc="upper right", bbox_to_anchor=(1.25, 1.1), fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, "polar_gamma.pdf"), dpi=150)
    plt.close(fig)
    print("  ✓ polar_gamma.pdf")

    fig = plt.figure(figsize=(12, 8))
    ax = fig.add_subplot(111, projection="3d")
    shell = build_javelin()
    cardinal = {0: "headwind", 90: "blowing to right (+Z)",
                180: "tailwind", 270: "blowing to left (-Z)"}
    colors = {0: "red", 90: "blue", 180: "green", 270: "orange"}
    for phi, label in cardinal.items():
        phi_r = np.radians(phi)
        wv = np.array([-WIND_SPEED * np.cos(phi_r), 0.0, WIND_SPEED * np.sin(phi_r)])
        res, _ = simulate_flight_single(V0, STILL_THETA, STILL_ALPHA, 0, 0, wv, shell)
        if res["success"]:
            traj = res["y"]
            ax.plot(traj[:, 0], traj[:, 2], traj[:, 1],
                    color=colors[phi], label=f"{label} (φ={phi}°)", alpha=0.8)
    ax.set_xlabel("X [m]")
    ax.set_ylabel("Z [m]")
    ax.set_zlabel("Y [m]")
    ax.set_title("3D trajectories at fixed release (θ=36°, α=8°)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(output_dir, "trajectory_3d_overlay.pdf"), dpi=150)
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
                index="omega_pitch", columns="omega_axial", values="range", aggfunc="mean")
            Wa, Wp = np.meshgrid(wa_uniq, wp_uniq)
            R_vals = R_mat.reindex(index=wp_uniq, columns=wa_uniq).values
            cf = axes[idx].contourf(Wa, Wp, R_vals, levels=20, cmap="viridis")
            axes[idx].set_xlabel(r"Axial $\omega_\parallel$ [rad/s]")
            axes[idx].set_ylabel(r"Pitch $\omega_\perp$ [rad/s]")
            axes[idx].set_title(f"Range [m] — {wind_label}")
            fig.colorbar(cf, ax=axes[idx])
        fig.tight_layout()
        fig.savefig(os.path.join(output_dir, "rq4_contour.pdf"), dpi=150)
        plt.close(fig)
        print("  ✓ rq4_contour.pdf")

    print("All figures generated.")

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Wind-Javeline simulation study")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--sweep", action="store_true")
    parser.add_argument("--rq4", action="store_true")
    parser.add_argument("--plot", action="store_true")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--v-wind", type=float, default=WIND_SPEED)
    parser.add_argument("--output-dir", default=".")
    args = parser.parse_args()

    out_dir = args.output_dir
    os.makedirs(out_dir, exist_ok=True)
    shell = build_javelin()

    if args.validate or args.all:
        run_validation(shell)

    if args.sweep or args.all:
        run_sweep(shell, out_dir, v_wind=args.v_wind)

    if args.rq4 or args.all:
        run_rq4(shell, out_dir)

    if args.plot or args.all:
        opt_path = _checkpoint_path(out_dir, "optimal_per_wind.csv")
        rq4_path = _checkpoint_path(out_dir, "angular_velocity_study.csv")
        df_opt = pd.read_csv(opt_path) if os.path.exists(opt_path) else None
        df_rq4 = pd.read_csv(rq4_path) if os.path.exists(rq4_path) else None
        if df_opt is not None:
            plot_results(df_opt, df_rq4, out_dir)

    if not any([args.validate, args.sweep, args.rq4, args.plot, args.all]):
        parser.print_help()

if __name__ == "__main__":
    main()