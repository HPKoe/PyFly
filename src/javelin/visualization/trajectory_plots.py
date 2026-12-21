"""
Trajectory and flight visualisation tools.
"""

import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D


def plot_trajectory_2d(t, y, labels=None, show=True):
    """
    Plot 2D trajectory projections: XY (side) and XZ (top).

    Parameters
    ----------
    t : ndarray (N,)
        Time vector [s].
    y : ndarray (N, 13)
        State history from 6-DOF simulation (or N×3 position).
    labels : tuple, optional
        (title, athlete_label).
    show : bool
        If True, call plt.show().

    Returns
    -------
    fig : matplotlib Figure
    """
    if y.ndim == 2 and y.shape[1] >= 3:
        x, z_pos = y[:, 0], y[:, 2]
        # For 6-DOF or simple trajectory
        if y.shape[1] >= 4:
            z = y[:, 2]
            y_pos = y[:, 1]
        else:
            y_pos = y[:, 1]
            z = np.zeros_like(x)
    else:
        x, y_pos, z = y[0], y[1], y[2]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))

    ax1.plot(x, y_pos, 'b-', linewidth=1.5)
    ax1.set_xlabel('X [m]')
    ax1.set_ylabel('Y [m]')
    ax1.set_title('Side View (XY)')
    ax1.grid(True, alpha=0.3)
    ax1.axis('equal')

    ax2.plot(x, z, 'b-', linewidth=1.5)
    ax2.set_xlabel('X [m]')
    ax2.set_ylabel('Z [m]')
    ax2.set_title('Top View (XZ)')
    ax2.grid(True, alpha=0.3)
    ax2.axis('equal')

    if labels:
        fig.suptitle(labels[0])
        if len(labels) > 1:
            ax1.text(0.02, 0.98, labels[1], transform=ax1.transAxes,
                     va='top', fontsize=10)

    plt.tight_layout()
    if show:
        plt.show()
    return fig


def plot_trajectory_3d(t, y, stride=10, show=True):
    """
    Plot 3D trajectory with orientation arrows.

    Parameters
    ----------
    t : ndarray (N,)
    y : ndarray (N, 13)
        Full 6-DOF state.
    stride : int
        Plot every `stride`-th orientation arrow.
    show : bool

    Returns
    -------
    fig : matplotlib Figure
    """
    from scipy.spatial.transform import Rotation as R

    x, y_pos, z = y[:, 0], y[:, 1], y[:, 2]

    fig = plt.figure(figsize=(10, 8))
    ax = fig.add_subplot(111, projection='3d')

    # Matplotlib's vertical axis is the third one, so height (Y) goes there.
    ax.plot(x, z, y_pos, 'b-', linewidth=1.5, label='Flight path')

    arrow_len = 0.3
    for i in range(0, len(y), stride):
        q = y[i, 6:10]
        R_mat = R.from_quat(q).as_matrix()
        orient = R_mat[:, 2]
        ax.quiver(x[i], z[i], y_pos[i],
                  orient[0], orient[2], orient[1],
                  length=arrow_len, color='r', alpha=0.6)

    ax.set_xlabel('X [m]')
    ax.set_ylabel('Z [m]')
    ax.set_zlabel('Y [m]')
    ax.set_title('3D Flight Trajectory')
    ax.legend()

    if show:
        plt.show()
    return fig


def animate_flight(t, y, show=True):
    """
    Animate the javelin flight (matplotlib animation).

    Parameters
    ----------
    t : ndarray
    y : ndarray (N, 13)
    show : bool
    """
    from matplotlib.animation import FuncAnimation

    x, y_pos, z = y[:, 0], y[:, 1], y[:, 2]

    fig = plt.figure(figsize=(10, 8))
    ax = fig.add_subplot(111, projection='3d')
    ax.plot(x, z, y_pos, 'b-', alpha=0.3)
    ax.set_xlabel('X [m]')
    ax.set_ylabel('Z [m]')
    ax.set_zlabel('Y [m]')
    ax.set_title('Javelin Flight Animation')

    point, = ax.plot([], [], [], 'ro', markersize=8)
    line, = ax.plot([], [], [], 'r-', alpha=0.5)

    def update(frame):
        point.set_data([x[frame]], [z[frame]])
        point.set_3d_properties([y_pos[frame]])
        line.set_data(x[:frame + 1], z[:frame + 1])
        line.set_3d_properties(y_pos[:frame + 1])
        return point, line

    ani = FuncAnimation(fig, update, frames=len(t), interval=20, blit=True)
    if show:
        plt.show()
    return ani
