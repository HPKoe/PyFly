"""Smoke tests: every script imports, and the runner knows all result scripts."""

import importlib.util
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def _load(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)        # no __main__: nothing runs
    return module


@pytest.mark.parametrize("path", sorted(p for p in SCRIPTS.glob("*.py")
                                         if p.name != "_phase4_profile.py"),
                         ids=lambda p: p.name)
def test_script_imports_without_running(path):
    module = _load(path)
    assert callable(getattr(module, "main", None))


def test_runner_lists_every_result_script():
    runner = _load(SCRIPTS / "regenerate_all.py")
    listed = {step[0] for steps in runner.RESULT_STEPS.values() for step in steps}
    assert all((SCRIPTS / name).exists() for name in listed)
    generators = {p.name for p in SCRIPTS.glob("_gen_*.py")}
    paper = {"_gen_latex_tables.py", "_gen_article_figures.py", "_gen_javelin_comparison.py",
             "_gen_aero_coefficients_all.py",
             "_gen_meta_model_figures.py"}
    assert generators - paper <= listed
