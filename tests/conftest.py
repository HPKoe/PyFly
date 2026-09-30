"""
Pytest configuration and common fixtures for javelin simulation tests.
"""

import pytest
import numpy as np
from pathlib import Path

# Add src to Python path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


@pytest.fixture
def sample_javelin():
    """Create a sample javelin object for testing."""
    from javelin.physics.javelin_class import Javelin
    from javelin.geometry.segments import mens_competition_javelin
    from javelin.geometry.hollow_shell import JavelinHollowShell
    
    shell = JavelinHollowShell(mens_competition_javelin())
    return Javelin.from_hollow_shell(
        shell=shell,
        position=[0.0, 1.8, 0.0],
        velocity=[20.0, 10.0, 0.0],
        orientation=[1.0, 0.0, 0.0],  # along X axis
        angular_velocity_body=[0.0, 0.0, 0.0],
    )


@pytest.fixture
def sample_shell():
    """Create a sample hollow shell for testing."""
    from javelin.geometry.segments import mens_competition_javelin
    from javelin.geometry.hollow_shell import JavelinHollowShell
    
    return JavelinHollowShell(mens_competition_javelin())


@pytest.fixture
def sample_state():
    """Create a sample state vector for 6-DOF testing."""
    state = np.zeros(13)
    state[0:3] = [0.0, 1.8, 0.0]  # position
    state[3:6] = [20.0, 10.0, 0.0]  # velocity
    state[6:10] = [1.0, 0.0, 0.0, 0.0]  # quaternion (identity)
    state[10:13] = [0.0, 0.0, 0.0]  # angular velocity
    return state


@pytest.fixture
def sample_csv_file():
    """Return path to a sample CSV file for integration testing."""
    csv_dir = Path(__file__).parent.parent / "DataCSV"
    if csv_dir.exists():
        csv_files = list(csv_dir.glob("*.csv"))
        if csv_files:
            return csv_files[0]
    return None