"""
Generate all figures for the manuscript using the latest sweep results.

Usage:
    python scripts/generate_figures.py --data-dir results_v0_30 --output-dir Doc/Paper1/figures
    python scripts/generate_figures.py --data-dir results_v0_30 --output-dir Doc/Paper1/figures --no-sweep-data
"""

import os
import sys
import argparse
import numpy as np
import pandas as pd

# Ensure src is on path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'src'))

from javelin.geometry.segments import mens_competition_javelin
from javelin.geometry.hollow_shell import JavelinHollowShell
from javelin.physics.params import (
    V0, RELEASE_HEIGHT, GRAVITY, RHO_AIR, REFERENCE_AREA,
)
from javelin.physics.javelin_class import Javelin
from javelin.physics.aerodynamics import DEFAULT_RHO, DEFAULT_AREA
from javelin.dynamics.equations_6dof import (
    compute_state_derivative, make_aero_forces_func,
    extract_state_from_javelin, update_javelin_from_state,
)
from javelin.dynamics.integrator import simulate_flight
from javelin.optimization.range_optimizer import maximize_range


# ---------------------------------------------------------------------------
def fig1_range_map_and_sensitivity(output_dir):
    """
    Figure 1: Range map (contour) and sensitivity curves.
    
    Left: 6-DOF range as function of (theta, alpha) at fixed v0.
    Right: Sensitivity slices through the optimum.
    """
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    shell = JavelinHollowShell(mens_competition_javelin())

    # --- Grid scan ---
    # Use coarser grid for speed; finer grid would take hours
    theta_range = np.arange(15, 55, 2.0)
    alpha_range = np.arange(-5, 30, 2.0)
    R_grid = np.full((len(alpha_range), len(theta_range)), np.nan)

    print("Computing range map grid...")
    n_total = len(theta_range) * len(alpha_range)
    n_done = 0
    for j, theta in enumerate(theta_range):
        for i, alpha in enumerate(alpha_range):
            theta_r = np.radians(theta)
            alpha_r = np.radians(alpha)
            vx = V0 * np.cos(theta_r)
            vy = V0 * np.sin(theta_r)
            axis_x = np.cos(theta_r + alpha_r)
            axis_y = np.sin(theta_r + alpha_r)
            javelin = Javelin.from_hollow_shell(
                shell=shell, position=[0, RELEASE_HEIGHT, 0],
                velocity=[vx, vy, 0], orientation=[axis_x, axis_y, 0],
            )
            aero_func = make_aero_forces_func(
                javelin, RHO_AIR, DEFAULT_AREA, use_men_coefficients=True,
                wind_velocity=None,
            )
            def rhs(t, y):
                return compute_state_derivative(
                    t, y, javelin.mass, javelin.I_perp, javelin.I_parallel,
                    gravity=GRAVITY, aero_forces_func=aero_func,
                )
            state0 = extract_state_from_javelin(javelin)
            result = simulate_flight(rhs, state0, dt=0.02, t_max=10.0)
            R_grid[i, j] = result.get("range", np.nan)
            n_done += 1
            if n_done % 100 == 0:
                print(f"  {n_done}/{n_total}")

    # Projectile range for comparison
    def projectile_range(v0, theta_deg, height, g):
        th = np.radians(theta_deg)
        vx = v0 * np.cos(th)
        vy = v0 * np.sin(th)
        t = (vy + np.sqrt(vy**2 + 2*g*height)) / g
        return vx * t

    R_proj = np.array([[projectile_range(V0, t, RELEASE_HEIGHT, GRAVITY)
                        for t in theta_range] for _ in alpha_range])

    # --- Plot ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

    # Left: range map
    T, A = np.meshgrid(theta_range, alpha_range)
    # Handle possible all-NaN grid
    r_min = np.nanmin(R_grid)
    r_max = np.nanmax(R_grid)
    if np.isnan(r_min) or np.isnan(r_max) or r_min == r_max:
        r_min, r_max = 0, 100
    levels = np.linspace(r_min, r_max, 15)
    cf = ax1.contourf(T, A, R_grid, levels=levels, cmap='viridis', alpha=0.8)
    cs = ax1.contour(T, A, R_proj, levels=levels, colors='white', linewidths=0.8, linestyles='--')
    ax1.clabel(cs, inline=True, fontsize=8)
    ax1.set_xlabel(r'Release angle $\theta_0$ [deg]')
    ax1.set_ylabel(r'Attack angle $\alpha_0$ [deg]')
    ax1.set_title(f'6-DOF range [m] at $v_0$={V0:.0f} m/s')
    fig.colorbar(cf, ax=ax1, label='Range [m]')

    # Right: sensitivity slices through optimum
    opt_idx = np.unravel_index(np.nanargmin(np.abs(R_grid - np.nanmax(R_grid))),
                               R_grid.shape)
    theta_opt = theta_range[opt_idx[1]]
    alpha_opt = alpha_range[opt_idx[0]]
    ax2.plot(theta_range, R_grid[opt_idx[0], :], 'b-', linewidth=2,
             label=f'At $\\alpha_0={alpha_opt:.1f}^\\circ$')
    ax2.plot(theta_range, R_proj[opt_idx[0], :], 'b--', alpha=0.5)
    ax2.plot([theta_opt], [np.nanmax(R_grid)], 'ro', markersize=8)
    ax2.axvline(theta_opt, color='r', linestyle=':', alpha=0.5)
    ax2.set_xlabel(r'Release angle $\theta_0$ [deg]')
    ax2.set_ylabel('Range [m]')
    ax2.set_title(f'Range sensitivity ($\\alpha_0={alpha_opt:.1f}^\\circ$)')
    ax2.legend()
    ax2.grid(True, alpha=0.3)

    fig.tight_layout()
    path = os.path.join(output_dir, 'range_map.png')
    fig.savefig(path, dpi=150)
    print(f"  ✓ {path}")
    plt.close(fig)

    # Save optimal values for reference
    print(f"  Optimum: θ*={theta_opt:.2f}°, α*={alpha_opt:.2f}°, "
          f"R*={np.nanmax(R_grid):.2f} m")
    return theta_opt, alpha_opt, np.nanmax(R_grid)


# ---------------------------------------------------------------------------
def fig2_polar_plots(data_dir, output_dir):
    """
    Figure 2: Polar plots of optimal theta, alpha, gamma vs wind direction.
    Uses data from wind_sweep.py output (optimal_per_wind.csv).
    """
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    csv_path = os.path.join(data_dir, 'optimal_per_wind.csv')
    if not os.path.exists(csv_path):
        print("  ! optimal_per_wind.csv not found, skipping Figure 2")
        return None, None, None

    df = pd.read_csv(csv_path)
    phi_rad = np.radians(df['phi_wind_deg'])

    fig, axes = plt.subplots(1, 3, figsize=(18, 6),
                             subplot_kw={'projection': 'polar'})

    # --- Panel A: theta* ---
    ax = axes[0]
    ax.plot(phi_rad, df['theta_opt'], 'b-o', markersize=4, label=r'$\theta^*$')
    ax.set_title(r'Optimal release angle $\theta^*$', pad=20, fontsize=12)
    ax.legend(loc='upper right', fontsize=10)

    # --- Panel B: alpha* ---
    ax = axes[1]
    ax.plot(phi_rad, df['alpha_opt'], 'r-s', markersize=4, label=r'$\alpha^*$')
    ax.set_title(r'Optimal attack angle $\alpha^*$', pad=20, fontsize=12)
    ax.legend(loc='upper right', fontsize=10)

    # --- Panel C: gamma* (attitude) + delta_R colormap ---
    ax = axes[2]
    sc = ax.scatter(phi_rad, df['gamma_opt'], c=df['delta_R'],
                    cmap='RdYlBu', s=30, vmin=-5, vmax=5)
    ax.set_title(r'Optimal attitude $\gamma^*$ (color = $\Delta\mathcal{R}$)',
                 pad=20, fontsize=12)
    cbar = fig.colorbar(sc, ax=ax, pad=0.1)
    cbar.set_label(r'$\Delta\mathcal{R}$ [m]', fontsize=10)

    # Common annotations.
    # Wind convention: v_wind = V*(-cos(phi), 0, +sin(phi)).
    #   phi=0   -> wind toward -X -> headwind (opposes throw)
    #   phi=90  -> wind toward +Z (thrower's right) -> blows to the right
    #   phi=180 -> wind toward +X -> tailwind
    #   phi=270 -> wind toward -Z (thrower's left) -> blows to the left
    for ax in axes:
        ax.set_theta_zero_location('N')  # 0 deg at top
        ax.set_theta_direction(-1)       # clockwise
        ax.set_xticks(np.radians([0, 90, 180, 270]))
        ax.set_xticklabels(['Headwind\n($\\phi=0^{\\circ}$)',
                            'Blowing to\nright ($90^{\\circ}$)',
                            'Tailwind\n($180^{\\circ}$)',
                            'Blowing to\nleft ($270^{\\circ}$)'],
                           fontsize=8)

    fig.tight_layout()
    path = os.path.join(output_dir, 'polar_theta_alpha.png')
    fig.savefig(path, dpi=150)
    print(f"  ✓ {path}")
    plt.close(fig)

    return df['theta_opt'].iloc[0], df['alpha_opt'].iloc[0], df['range_opt'].iloc[0]


# ---------------------------------------------------------------------------
def fig_trajectory_example(output_dir):
    """
    Example trajectory: 6-DOF vs projectile, with AoA evolution.
    Replaces the old trayectory_example.png.
    """
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    shell = JavelinHollowShell(mens_competition_javelin())

    theta_deg = 36.0
    alpha_deg = 8.0
    theta = np.radians(theta_deg)
    alpha = np.radians(alpha_deg)
    vx = V0 * np.cos(theta)
    vy = V0 * np.sin(theta)
    axis_x = np.cos(theta + alpha)
    axis_y = np.sin(theta + alpha)

    javelin = Javelin.from_hollow_shell(
        shell=shell, position=[0, RELEASE_HEIGHT, 0],
        velocity=[vx, vy, 0], orientation=[axis_x, axis_y, 0],
    )
    aero_func = make_aero_forces_func(
        javelin, RHO_AIR, DEFAULT_AREA, use_men_coefficients=True,
        wind_velocity=None,
    )
    def rhs(t, y):
        return compute_state_derivative(
            t, y, javelin.mass, javelin.I_perp, javelin.I_parallel,
            gravity=GRAVITY, aero_forces_func=aero_func,
        )
    state0 = extract_state_from_javelin(javelin)
    result = simulate_flight(rhs, state0, dt=0.01, t_max=10.0)

    # Projectile model
    def proj_trajectory(v0, theta_deg, height, g, t_max, dt=0.01):
        th = np.radians(theta_deg)
        vx = v0 * np.cos(th)
        vy = v0 * np.sin(th)
        n = int(t_max / dt)
        t = np.arange(n) * dt
        x = vx * t
        y = height + vy * t - 0.5 * g * t**2
        return t, x, y

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))

    if result['success'] and result['y'] is not None:
        traj = result['y']
        t_hist = result['t']

        # Left: trajectory
        ax1.plot(traj[:, 0], traj[:, 1], 'b-', linewidth=2, label='6-DOF simulation')
        t_p, x_p, y_p = proj_trajectory(V0, theta_deg, RELEASE_HEIGHT, GRAVITY,
                                         result['impact_time'] or 5.0)
        ax1.plot(x_p, y_p, 'k--', linewidth=1.5, label='Projectile (vacuum)')
        ax1.set_xlabel('X [m]')
        ax1.set_ylabel('Y [m]')
        ax1.set_title(f'Trajectory ($v_0$={V0:.0f} m/s, $\\theta_0$={theta_deg}°, '
                      f'$\\alpha_0$={alpha_deg}°)')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        ax1.set_aspect('equal')

        # Right: AoA evolution
        from javelin.physics.aerodynamics import compute_aerodynamic_state
        j2 = Javelin.from_hollow_shell(
            shell=shell, position=[0, RELEASE_HEIGHT, 0],
            velocity=[vx, vy, 0], orientation=[axis_x, axis_y, 0],
        )
        alphas = []
        for s in traj:
            update_javelin_from_state(j2, s)
            aero = compute_aerodynamic_state(j2, np.zeros(3))
            alphas.append(np.degrees(aero['alpha_total']))

        ax2.plot(t_hist[:len(alphas)], alphas, 'r-', linewidth=2)
        ax2.axhline(0, color='gray', linestyle='--', linewidth=0.5)
        ax2.set_xlabel('Time [s]')
        ax2.set_ylabel(r'$\alpha$ [deg]')
        ax2.set_title('Angle of attack vs time')
        ax2.grid(True, alpha=0.3)

    fig.tight_layout()
    path = os.path.join(output_dir, 'trajectory_example.png')
    fig.savefig(path, dpi=150)
    print(f"  ✓ {path}")
    plt.close(fig)


# ---------------------------------------------------------------------------
def fig_aero_coefficients(output_dir):
    """
    Plot CD(alpha) and CL(alpha) curves.
    """
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    from javelin.physics.params import (
        drag_coefficient_men, lift_coefficient_men,
        drag_coefficient_women, lift_coefficient_women,
    )

    alpha_range = np.linspace(0, 90, 200)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

    # CD
    ax1.plot(alpha_range, [drag_coefficient_men(a) for a in alpha_range],
             'b-', linewidth=2, label='Men')
    ax1.plot(alpha_range, [drag_coefficient_women(a) for a in alpha_range],
             'r--', linewidth=2, label='Women')
    ax1.set_xlabel(r'$\alpha$ [deg]')
    ax1.set_ylabel(r'$C_D$')
    ax1.set_title('Drag coefficient')
    ax1.legend()
    ax1.grid(True, alpha=0.3)

    # CL
    ax2.plot(alpha_range, [lift_coefficient_men(a) for a in alpha_range],
             'b-', linewidth=2, label='Men')
    ax2.plot(alpha_range, [lift_coefficient_women(a) for a in alpha_range],
             'r--', linewidth=2, label='Women')
    ax2.set_xlabel(r'$\alpha$ [deg]')
    ax2.set_ylabel(r'$C_L$')
    ax2.set_title('Lift coefficient')
    ax2.legend()
    ax2.grid(True, alpha=0.3)

    fig.tight_layout()
    path = os.path.join(output_dir, 'aero_coefficients.png')
    fig.savefig(path, dpi=150)
    print(f"  ✓ {path}")
    plt.close(fig)


# ---------------------------------------------------------------------------
def fig_3d_trajectory_overlay(data_dir, output_dir):
    """
    3D trajectory overlay for cardinal wind directions.
    Uses data from simulation, not from CSV.
    """
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d import Axes3D

    shell = JavelinHollowShell(mens_competition_javelin())
    WIND_SPEED = 5.0

    fig = plt.figure(figsize=(12, 8))
    ax = fig.add_subplot(111, projection='3d')

    cardinal = {0: 'Headwind', 90: 'Crosswind +Z', 180: 'Tailwind', 270: 'Crosswind -Z'}
    colors = {0: 'red', 90: 'blue', 180: 'green', 270: 'orange'}

    for phi, label in cardinal.items():
        phi_r = np.radians(phi)
        wind = np.array([-WIND_SPEED * np.cos(phi_r), 0.0, WIND_SPEED * np.sin(phi_r)])

        theta = np.radians(36)
        alpha = np.radians(8)
        vx = V0 * np.cos(theta)
        vy = V0 * np.sin(theta)
        axis_x = np.cos(theta + alpha)
        axis_y = np.sin(theta + alpha)

        j = Javelin.from_hollow_shell(
            shell=shell, position=[0, RELEASE_HEIGHT, 0],
            velocity=[vx, vy, 0], orientation=[axis_x, axis_y, 0],
        )
        af = make_aero_forces_func(
            j, RHO_AIR, DEFAULT_AREA, use_men_coefficients=True,
            wind_velocity=wind,
        )
        def rhs(t, y):
            return compute_state_derivative(
                t, y, j.mass, j.I_perp, j.I_parallel,
                gravity=GRAVITY, aero_forces_func=af,
            )
        res = simulate_flight(rhs, extract_state_from_javelin(j), dt=0.01, t_max=10.0)
        if res['success'] and res['y'] is not None:
            traj = res['y']
            ax.plot(traj[:, 0], traj[:, 2], traj[:, 1],
                    color=colors[phi], label=f'{label} (φ={phi}°)', alpha=0.8)

    ax.set_xlabel('X [m]')
    ax.set_ylabel('Z [m]')
    ax.set_zlabel('Y [m]')
    ax.set_title(f'3D trajectories at fixed release (θ=36°, α=8°, v₀={V0} m/s)')
    ax.legend()

    fig.tight_layout()
    path = os.path.join(output_dir, 'trajectory_3d_overlay.png')
    fig.savefig(path, dpi=150)
    print(f"  ✓ {path}")
    plt.close(fig)


# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description='Generate manuscript figures')
    parser.add_argument('--data-dir', default='results_v0_30',
                        help='Directory with sweep CSV data')
    parser.add_argument('--output-dir', default='Doc/Paper1/figures',
                        help='Directory for output figures')
    parser.add_argument('--no-sweep-data', action='store_true',
                        help='Skip figures that need sweep CSV data')
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)

    print("=" * 60)
    print("Generating manuscript figures")
    print(f"  Data dir: {args.data_dir}")
    print(f"  Output dir: {args.output_dir}")
    print("=" * 60)

    # Always generate these (no sweep data needed)
    fig_aero_coefficients(args.output_dir)
    fig_trajectory_example(args.output_dir)
    fig_3d_trajectory_overlay(args.data_dir, args.output_dir)
    fig1_range_map_and_sensitivity(args.output_dir)

    # These need sweep CSV data
    if not args.no_sweep_data:
        fig2_polar_plots(args.data_dir, args.output_dir)

    print("\nAll figures generated.")


if __name__ == '__main__':
    main()
