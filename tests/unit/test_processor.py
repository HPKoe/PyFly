"""
Unit tests for data processor module.
"""

import pytest
import numpy as np
import pandas as pd
from pathlib import Path
import tempfile
import os

from javelin.data.processor import process_csv, _validate_value


class TestValidateValue:
    def test_valid_value(self):
        """Valid value should return True."""
        assert _validate_value(1.0) is True
        assert _validate_value(0.001) is True
    
    def test_nan_value(self):
        """NaN should return False."""
        assert _validate_value(np.nan) is False
    
    def test_zero_value(self):
        """Zero should return False."""
        assert _validate_value(0.0) is False
    
    def test_negative_value(self):
        """Negative value should return True."""
        assert _validate_value(-1.0) is True


class TestProcessCSV:
    def test_process_nonexistent_file(self):
        """Processing nonexistent file should raise error."""
        with pytest.raises((FileNotFoundError, ValueError)):
            process_csv("nonexistent.csv")
    
    def test_process_empty_csv(self):
        """Processing CSV with too few points should raise error."""
        # Create a minimal CSV with columns
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
            f.write("CG_JAVX,CG_JAVY,CG_JAVZ,JAV_FX,JAV_FY,JAV_FZ\n")
            f.write("1.0,2.0,3.0,4.0,5.0,6.0\n")  # only one row
            temp_path = f.name
        
        try:
            with pytest.raises(ValueError, match="Too few valid data points"):
                process_csv(temp_path)
        finally:
            os.unlink(temp_path)
    
    def test_synthetic_throw_with_known_release(self, tmp_path):
        """Vertical acceleration 60 sin(pi (t - 0.1) / 0.3): T1 = 0.1 s, T2 = 0.4 s."""
        t = np.arange(0.03, 0.45, 1 / 300.0)
        phase = np.pi * (t - 0.1) / 0.3
        c = 60.0 * 0.3 / np.pi
        # vy = c (1 - cos(phase)), so vy(T1) = 0 and vy(T2) = 2 c
        y = 1.2 + c * ((t - 0.1) - 0.3 / np.pi * np.sin(phase))
        x = 6.0 * t + 0.5 * 30.0 * t**2          # vx(T2) = 18 m/s
        z = np.full_like(t, 0.5)
        gamma, yaw = np.radians(40.0), np.radians(5.0)      # nose 5 deg to the right
        pd.DataFrame({                            # recorded towards -X, Y and Z swapped
            "CG_JAVX": -x, "CG_JAVY": z, "CG_JAVZ": y,
            "JAV_FX": -(x + 0.9 * np.cos(gamma) * np.cos(yaw)),
            "JAV_FY": z + 0.9 * np.cos(gamma) * np.sin(yaw),
            "JAV_FZ": y + 0.9 * np.sin(gamma),
        }).to_csv(tmp_path / "synthetic.csv", index=False)

        r = process_csv(tmp_path / "synthetic.csv", use_6dof_range=False)

        t0 = t[0]                                 # file time starts at zero
        assert r["label"] == "synthetic"
        assert r["T1"] + t0 == pytest.approx(0.1, abs=1e-3)
        assert r["T2"] + t0 == pytest.approx(0.4, abs=1e-3)
        assert r["v0x"] == pytest.approx(18.0, rel=5e-3)
        assert r["v0y"] == pytest.approx(2 * c, rel=5e-3)
        assert r["theta"] == pytest.approx(np.degrees(np.arctan2(2 * c, 18.0)), abs=0.3)
        assert r["axis_elevation"] == pytest.approx(40.0, abs=1e-6)
        assert r["axis_yaw"] == pytest.approx(5.0, abs=1e-6)
        assert r["pitch_rate"] == pytest.approx(0.0, abs=1e-6)


DATA = Path(__file__).resolve().parents[2] / "DataCSV"


class TestFlightRange:
    def test_range_6dof_is_the_simulated_tip_distance(self):
        """The axis elevation must not be added to theta a second time."""
        from javelin.dynamics.flight import simulate_release
        r = process_csv(DATA / "AH_03.csv")
        gamma, yaw = np.radians([r["axis_elevation"], r["axis_yaw"]])
        res = simulate_release(
            r["v0"], r["theta"], 0.0,
            orientation=[np.cos(gamma) * np.cos(yaw), np.sin(gamma),
                         np.cos(gamma) * np.sin(yaw)],
            release_height=r["release_height"], omega_pitch=r["pitch_rate"], dt=0.002)
        assert r["range_6dof"] == pytest.approx(res["tip_distance"], abs=1e-9)
        assert abs(r["range_6dof"] - r["range_simple"]) < 2.0

    def test_invalid_flight_is_reported(self, monkeypatch):
        import javelin.data.processor as processor
        monkeypatch.setattr(processor, "simulate_release", lambda *a, **k: {
            "success": True, "out_of_validity": True, "tip_distance": 40.0,
            "out_of_validity_reasons": ["landing not tip-first"]})
        with pytest.warns(UserWarning, match="not tip-first"):
            r = process_csv(DATA / "AH_03.csv")
        assert np.isnan(r["range_6dof"])

    def test_range_is_not_filled_in_without_a_simulation(self):
        assert np.isnan(process_csv(DATA / "AH_03.csv", use_6dof_range=False)["range_6dof"])


def test_potential_energy_uses_the_rise_during_the_throw():
    r = process_csv(DATA / "AH_03.csv", use_6dof_range=False)
    df = pd.read_csv(DATA / "AH_03.csv")
    height = lambda T: np.interp(T, np.arange(len(df)) / 300.0, df["CG_JAVZ"])
    rise = height(r["T2"]) - height(r["T1"])
    assert 0.0 < rise < 1.5
    assert r["dy"] == pytest.approx(rise, abs=1e-3)
    assert r["dE_h"] == pytest.approx(0.8006 * 9.81267 * rise, rel=0.01)


def test_throw_direction_does_not_matter(tmp_path):
    """The same throw recorded towards +X (turned by 180 deg about the vertical)."""
    df = pd.read_csv(DATA / "MV_01.csv")
    for col in ("CG_JAVX", "JAV_FX", "CG_JAVY", "JAV_FY"):
        df[col] = -df[col]
    df.to_csv(tmp_path / "MV_01.csv", index=False)
    a = process_csv(DATA / "MV_01.csv")
    b = process_csv(tmp_path / "MV_01.csv")
    assert a["v0x"] > 0
    for key in a.keys() - {"label"}:
        assert a[key] == pytest.approx(b[key], rel=1e-9), key


def test_a_gap_does_not_create_false_speeds(tmp_path):
    df = pd.read_csv(DATA / "AH_03.csv")
    full = process_csv(DATA / "AH_03.csv", use_6dof_range=False)
    df.loc[40:42, "CG_JAVX"] = np.nan       # three lost frames during the run-up
    df.to_csv(tmp_path / "gap.csv", index=False)
    gap = process_csv(tmp_path / "gap.csv", use_6dof_range=False)
    assert gap["v0"] == pytest.approx(full["v0"], rel=1e-3)
    assert gap["max_power"] == pytest.approx(full["max_power"], rel=0.02)


def test_start_of_acceleration_does_not_depend_on_the_recording(tmp_path):
    """TR_02 has five zeros before the peak; cut the file after the first ones."""
    cut = 40
    pd.read_csv(DATA / "TR_02.csv").iloc[cut:].to_csv(tmp_path / "cut.csv", index=False)
    full = process_csv(DATA / "TR_02.csv", use_6dof_range=False)
    short = process_csv(tmp_path / "cut.csv", use_6dof_range=False)
    assert short["T1"] + cut / 300.0 == pytest.approx(full["T1"], abs=1e-4)
    assert short["dt"] == pytest.approx(full["dt"], abs=1e-4)
