"""Every subpackage can be imported on its own and offers its main functions."""

import subprocess
import sys

import pytest


@pytest.mark.parametrize("statement", [
    "from pyfly.geometry import JavelinHollowShell, mens_competition_javelin",
    "from pyfly.physics import Javelin",
    "from pyfly.dynamics import simulate_release, validate_flight",
    "from pyfly.optimization import maximize_range",
    "from pyfly.data import process_csv",
    "import pyfly.dynamics.acceleration",
])
def test_import_in_a_fresh_interpreter(statement):
    """A fresh process catches circular imports that depend on the order."""
    code = f"import sys; sys.path[:0] = {sys.path!r}; {statement}"
    subprocess.run([sys.executable, "-c", code], check=True)
