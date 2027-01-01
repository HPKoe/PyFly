"""Tests for provenance headers and the release speed and height sweeps."""

import pandas as pd
import pytest

from pyfly.analysis import provenance
from pyfly.implements.javelin.studies import release_speed


def test_csv_roundtrip_with_provenance(tmp_path):
    df = pd.DataFrame({"a": [1, 2], "b": [0.5, 1.5]})
    path = tmp_path / "sub" / "x.csv"
    provenance.write_csv(path, df, v0=30.0)
    pd.testing.assert_frame_equal(provenance.read_csv(path), df)
    info = provenance.read_info(path)
    assert info["v0"] == "30.0"
    assert {"commit", "numpy", "scipy"} <= info.keys()


def test_every_height_gets_its_own_optimisation(monkeypatch):
    seen = []

    def fake(v0, release_height, **kwargs):
        seen.append(release_height)
        return {"theta_opt": 43.0 - release_height, "alpha_opt": 0.4,
                "n_evaluations": 1, "success": True}
    monkeypatch.setattr(release_speed, "maximize_range", fake)
    df = release_speed.height_sweep(30.0, heights=[1.8, 2.2])
    assert seen == [1.8, 2.2]
    assert df["theta_opt"].tolist() == pytest.approx([41.2, 40.8])
    assert df["tip_distance_m"].is_monotonic_increasing
