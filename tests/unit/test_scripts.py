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


@pytest.mark.parametrize("path", sorted(p for p in SCRIPTS.rglob("*.py")
                                         if p.name != "_phase4_profile.py"),
                         ids=lambda p: str(p.relative_to(SCRIPTS)))
def test_script_imports_without_running(path):
    module = _load(path)
    assert callable(getattr(module, "main", None))


def test_runner_lists_every_result_script():
    runner = _load(SCRIPTS / "regenerate_all.py")
    listed = {step[0] for steps in runner.RESULT_STEPS.values() for step in steps}
    assert all((SCRIPTS / name).exists() for name in listed)
    results = {str(p.relative_to(SCRIPTS)) for p in SCRIPTS.glob("*/results/*.py")}
    assert results == listed


def test_figure_scripts_run_in_the_paper_step():
    source = (SCRIPTS / "regenerate_all.py").read_text()
    for path in SCRIPTS.glob("*/figures/*.py"):
        assert f'"{path.relative_to(SCRIPTS)}"' in source, path.name


def test_scripts_are_sorted_by_implement_and_output():
    loose = [p.name for p in SCRIPTS.glob("*.py") if p.name != "regenerate_all.py"]
    assert not loose
    for path in SCRIPTS.rglob("*.py"):
        parts = path.relative_to(SCRIPTS).parts
        if len(parts) > 1:
            assert len(parts) == 3 and parts[1] in ("results", "figures"), path
