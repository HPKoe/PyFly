"""Tests for the resume logic of scripts/wind_sweep.py (without optimisations)."""

import importlib.util
from pathlib import Path

import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "wind_sweep.py"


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
