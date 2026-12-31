"""Best release per wind direction for every men's model (studies.wind_models)."""

import pandas as pd
import pytest

from pyfly.implements.javelin.studies import wind_models as wm


def test_mirror_gives_the_full_circle():
    half = pd.DataFrame({"model": "m", "phi_deg": [0.0, 90.0, 180.0], "sideslip_opt_deg": [0.5, -7.0, 0.1],
                         "lateral_m": [0.0, 3.0, 0.0], "tip_distance_m": [90.0, 91.0, 92.0]})
    full = wm.mirror(half).set_index("phi_deg")
    assert list(full.index) == [0.0, 90.0, 180.0, 270.0]
    assert full.loc[270.0, "sideslip_opt_deg"] == 7.0 and full.loc[270.0, "lateral_m"] == -3.0
    assert full.loc[270.0, "tip_distance_m"] == 91.0 and full.loc[270.0, "mirrored"]


def test_only_mens_models():
    assert "best1995_a86" in wm.MODELS and "meta" in wm.MODELS
    assert not any(m.endswith("women") or m in ("best1995_a91", "best1995_a90") for m in wm.MODELS)


def test_standard_model_headwind_case_matches_the_wind_sideslip_study():
    row = wm.wind_polar(models=("best1995_a86",), phi_step=180.0)
    head = row[row["phi_deg"] == 0.0].iloc[0]
    assert head["valid"] and head["tip_distance_m"] == pytest.approx(90.26, abs=0.05)
