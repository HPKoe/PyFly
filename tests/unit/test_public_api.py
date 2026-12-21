"""Every subpackage can be imported on its own and offers its main functions."""

import subprocess
import sys

import pytest


@pytest.mark.parametrize("statement", [
    "from javelin.geometry import JavelinHollowShell, mens_competition_javelin",
    "from javelin.physics import Javelin",
    "from javelin.dynamics import simulate_release, validate_flight",
    "from javelin.optimization import maximize_range",
    "from javelin.data import process_csv",
    "import javelin.dynamics.acceleration",
])
def test_import_in_a_fresh_interpreter(statement):
    """A fresh process catches circular imports that depend on the order."""
    code = f"import sys; sys.path[:0] = {sys.path!r}; {statement}"
    subprocess.run([sys.executable, "-c", code], check=True)
