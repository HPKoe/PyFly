"""Every subpackage can be imported on its own and offers its main functions."""

import subprocess
import sys

import pytest


@pytest.mark.parametrize("statement", [
    "from pyfly.core import Environment, fly",
    "from pyfly.implements.javelin import maximize_range, mens_competition_javelin",
    "from pyfly.implements.javelin.models import build_model",
    "from pyfly.implements.javelin.javelin_class import Javelin",
])
def test_import_in_a_fresh_interpreter(statement):
    """A fresh process catches circular imports that depend on the order."""
    code = f"import sys; sys.path[:0] = {sys.path!r}; {statement}"
    subprocess.run([sys.executable, "-c", code], check=True)


def test_subpackages_export_their_functions():
    import pyfly.analysis as analysis
    import pyfly.optimization as optimization
    import pyfly.visualization as visualization
    for module in (analysis, optimization, visualization):
        assert module.__all__
        for name in module.__all__:
            assert callable(getattr(module, name))
