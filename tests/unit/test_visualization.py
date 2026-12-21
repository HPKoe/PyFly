"""Smoke and content tests for the plotting functions."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytest

from pyfly.implements.javelin.flight import simulate_release
from pyfly.visualization.range_maps import plot_range_map, plot_sensitivity_curves
from pyfly.visualization.trajectory_plots import (
    animate_flight, plot_trajectory_2d, plot_trajectory_3d,
)


@pytest.fixture(autouse=True)
def _close_figures():
    yield
    plt.close("all")


@pytest.fixture(scope="module")
def flight():
    res = simulate_release(20.0, 35.0, 0.0, wind_velocity=[0, 0, 5], dt=0.02)
    return res["t"], res["y"]


def test_range_map_marks_the_optimum():
    theta, alpha = np.array([10.0, 20.0, 30.0, 40.0]), np.array([-5.0, 0.0, 5.0])
    ranges = np.zeros((4, 3))
    ranges[3, 1] = 80.0
    ax = plot_range_map(theta, alpha, ranges, show=False).axes[0]
    marker = ax.lines[-1]
    assert (marker.get_xdata()[0], marker.get_ydata()[0]) == (40.0, 0.0)


def test_height_is_on_the_vertical_axis(flight):
    t, y = flight
    ax = plot_trajectory_3d(t, y, stride=50, show=False).axes[0]
    _, lateral, vertical = ax.lines[0].get_data_3d()
    assert np.allclose(vertical, y[:, 1]) and np.allclose(lateral, y[:, 2])
    assert ax.get_zlabel().startswith("Y")


def test_other_plots_run(flight):
    t, y = flight
    plot_trajectory_2d(t, y, labels=("title", "note"), show=False)
    plot_sensitivity_curves("theta", np.arange(3), np.array([1.0, 3.0, 2.0]),
                            fixed_params={"v0": 30}, show=False)
    animate_flight(t, y, show=False)._draw_was_started = True


def test_disc_flight_plot():
    import matplotlib
    matplotlib.use("Agg")
    from pyfly.implements.discus import simulate_throw
    from pyfly.visualization.trajectory_plots import plot_disc_flight
    throw = simulate_throw(25.0, 35.0, 30.0, 55.0, dt=0.01)
    fig = plot_disc_flight(throw["t"], throw["y"], show=False)
    assert len(fig.axes) == 3
    assert len(fig.axes[0].patches) > 5          # disc outlines drawn
