"""
Range map and sensitivity plots for javelin release optimisation.
"""

import numpy as np
import matplotlib.pyplot as plt


def plot_range_map(theta_range, alpha_range, range_matrix, show=True):
    """
    Heatmap of range as a function of release angle and attack angle.

    Parameters
    ----------
    theta_range : ndarray (M,)
        Release angle values [degrees].
    alpha_range : ndarray (N,)
        Attack angle values [degrees].
    range_matrix : ndarray (M, N)
        Range for each (theta, alpha) combination [m].
    show : bool

    Returns
    -------
    fig : matplotlib Figure
    """
    fig, ax = plt.subplots(figsize=(10, 8))
    T, A = np.meshgrid(theta_range, alpha_range)
    im = ax.contourf(T, A, range_matrix.T, levels=20, cmap='viridis')
    plt.colorbar(im, ax=ax, label='Range [m]')

    ax.set_xlabel('Release Angle θ [deg]')
    ax.set_ylabel('Attack Angle α [deg]')
    ax.set_title('Range Map')

    i_opt = np.unravel_index(np.argmax(range_matrix), range_matrix.shape)
    ax.plot(theta_range[i_opt[1]], alpha_range[i_opt[0]], 'r*', markersize=15,
            label=f'Optimum: θ={theta_range[i_opt[1]]:.1f}°, α={alpha_range[i_opt[0]]:.1f}°')
    ax.legend()

    if show:
        plt.show()
    return fig


def plot_sensitivity_curves(param_name, param_values, range_values,
                            fixed_params=None, show=True):
    """
    Plot range vs a single parameter with others fixed.

    Parameters
    ----------
    param_name : str
        Parameter name for x-axis label.
    param_values : ndarray
        Parameter values.
    range_values : ndarray
        Corresponding ranges [m].
    fixed_params : dict, optional
        Fixed parameter values to display.
    show : bool

    Returns
    -------
    fig : matplotlib Figure
    """
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(param_values, range_values, 'b.-', linewidth=1.5)
    ax.set_xlabel(param_name)
    ax.set_ylabel('Range [m]')
    ax.set_title(f'Range Sensitivity to {param_name}')
    ax.grid(True, alpha=0.3)

    i_max = np.argmax(range_values)
    ax.plot(param_values[i_max], range_values[i_max], 'ro', markersize=8)
    ax.annotate(f'Optimum: {param_values[i_max]:.2f}',
                xy=(param_values[i_max], range_values[i_max]),
                xytext=(5, 5), textcoords='offset points')

    if fixed_params:
        text = '\n'.join(f'{k} = {v}' for k, v in fixed_params.items())
        ax.text(0.02, 0.98, text, transform=ax.transAxes,
                va='top', fontsize=9, bbox=dict(boxstyle='round', alpha=0.1))

    if show:
        plt.show()
    return fig
