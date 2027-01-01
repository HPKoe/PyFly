"""Tests for the resume logic of scripts/javelin/results/wind_sweep.py (without optimisations)."""

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "javelin" / "results" / "wind_sweep.py"


@pytest.fixture
def sweep(monkeypatch):
    spec = importlib.util.spec_from_file_location("wind_sweep", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _row(phi, valid=True):
    return {"phi_deg": phi, "range_opt": 90.0, "valid": valid}


def test_same_settings_resume_and_failed_directions_are_repeated(sweep, tmp_path):
    path, settings = tmp_path / "s.csv", sweep.sweep_settings(5.0)
    sweep.save_rows(path, [_row(5.0), _row(0.0), _row(10.0, valid=False)], settings)
    assert sweep.load_finished(path, settings)["phi_deg"].tolist() == [0.0, 5.0]


def test_another_wind_speed_is_not_resumed(sweep, tmp_path):
    path = tmp_path / "s.csv"
    sweep.save_rows(path, [_row(0.0)], sweep.sweep_settings(5.0))
    with pytest.raises(SystemExit, match="v_wind: 5 -> 10"):
        sweep.load_finished(path, sweep.sweep_settings(10.0))


def test_another_model_version_is_not_resumed(sweep, tmp_path, monkeypatch):
    path = tmp_path / "s.csv"
    sweep.save_rows(path, [_row(0.0)], sweep.sweep_settings(5.0))
    monkeypatch.setattr(sweep, "model_fingerprint", lambda: "other")
    with pytest.raises(SystemExit, match="model"):
        sweep.load_finished(path, sweep.sweep_settings(5.0))


def test_files_without_provenance_are_left_alone(sweep, tmp_path):
    path = tmp_path / "s.csv"
    pd.DataFrame([_row(0.0)]).to_csv(path, index=False)
    before = path.read_text()
    with pytest.raises(SystemExit):
        sweep.load_finished(path, sweep.sweep_settings(5.0))
    assert path.read_text() == before


def test_unreadable_file_is_not_treated_as_empty(sweep, tmp_path):
    path, settings = tmp_path / "s.csv", sweep.sweep_settings(5.0)
    path.write_text(sweep.provenance_header(**settings) + "\n")
    with pytest.raises(SystemExit, match="cannot be read"):
        sweep.load_finished(path, settings)


def test_another_aerodynamic_model_gets_its_own_files(sweep, tmp_path):
    assert sweep.result_name("wind_sweep.csv") == "wind_sweep.csv"
    assert sweep.result_name("wind_sweep.csv", sweep.DEFAULT_MODEL) == "wind_sweep.csv"
    assert (sweep.result_name("wind_sweep.csv", "hubbard1987")
            == "wind_sweep_hubbard1987.csv")
    path = tmp_path / "s.csv"
    sweep.save_rows(path, [_row(0.0)], sweep.sweep_settings(5.0))
    with pytest.raises(SystemExit, match="aero_model"):
        sweep.load_finished(path, sweep.sweep_settings(5.0, "hubbard1987"))


def test_files_from_before_the_model_option_count_as_the_standard_model(sweep, tmp_path):
    path, settings = tmp_path / "s.csv", sweep.sweep_settings(5.0)
    old = {k: v for k, v in settings.items() if k != "aero_model"}
    sweep.save_rows(path, [_row(0.0)], old)
    assert sweep.load_finished(path, settings)["phi_deg"].tolist() == [0.0]
