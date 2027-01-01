"""Meta-model of the javelin coefficients (models.meta_statistics) and the
propagation of its confidence interval (studies.meta_model)."""

import numpy as np
import pandas as pd
import pytest
from scipy.stats import t as student_t

from pyfly.implements.javelin import params
from pyfly.implements.javelin.models import (
    META_ALPHA_LIMITS, META_SOURCES, build_model, list_models, meta_statistics,
)
from pyfly.implements.javelin.studies import meta_model as mm


@pytest.fixture(scope="module")
def stats():
    return meta_statistics()


def test_only_plausible_sources_enter():
    every = {s for sources in META_SOURCES.values() for s in sources}
    assert "hubbard1987" not in every and "gonzalez2019" not in every
    assert "bestbartlett1988" not in META_SOURCES["drag"]
    assert not any(s.startswith(("chowdhury", "blocken")) for s in META_SOURCES["moment"])
    assert "best1995_a86" in META_SOURCES["moment"]


def test_mean_is_the_mean_of_the_sources(stats):
    i = int(10.0 / 0.5)
    lifts = [build_model(s, params.DEFAULT_SHELL).lift(10.0) for s in META_SOURCES["lift"]]
    assert stats["lift"]["mean"][i] == pytest.approx(np.mean(lifts))
    assert stats["lift"]["n"][i] == len(lifts)


def test_limited_sources_drop_out_above_their_limit(stats):
    alpha = stats["drag"]["alpha"]
    limited = sum(1 for s in META_SOURCES["drag"] if s in META_ALPHA_LIMITS)
    assert stats["drag"]["n"][alpha == 20.0][0] == len(META_SOURCES["drag"])
    assert stats["drag"]["n"][alpha == 25.0][0] == len(META_SOURCES["drag"]) - limited


def test_confidence_interval_uses_student_t(stats):
    st = stats["moment"]
    i = int(30.0 / 0.5)
    sd = np.std(st["values"][:, i], ddof=1)
    expected = student_t.ppf(0.975, 2) * sd / np.sqrt(3)
    assert st["half_width"][i] == pytest.approx(expected)
    assert np.all(st["half_width"][1:] > 0.0)


def test_variants_shift_by_one_standard_error(stats):
    names = set(list_models())
    assert {"meta", *(v for v in mm.VARIANTS)} <= names
    shell = params.DEFAULT_SHELL
    mean, hi = build_model("meta", shell), build_model("meta_drag_hi", shell)
    se = stats["drag"]["se"][int(25.0 / 0.5)]
    assert hi.drag(25.0) - mean.drag(25.0) == pytest.approx(se)
    assert build_model("meta_moment_lo", shell).lift(25.0) == pytest.approx(mean.lift(25.0))
    assert mean.valid_deg == (0.0, 30.0) and mean.lift(0.0) == 0.0 and mean.moment(0.0) == 0.0


def test_combine_is_the_root_sum_of_squares():
    rows = [{"variant": "meta", "phi_deg": 0.0, "v_wind": 5.0, "lateral_m": 0.0,
             "alpha_max_deg": 20.0, "valid": True,
             **{o: 10.0 for o in mm.OUTPUTS}}]
    for q, delta in zip(mm.QUANTITIES, (1.0, 2.0, 3.0)):
        for tag, sign in (("hi", 1), ("lo", -1)):
            rows.append({**rows[0], "variant": f"meta_{q}_{tag}",
                         **{o: 10.0 + sign * delta for o in mm.OUTPUTS}})
    row = mm.combine(pd.DataFrame(rows))
    half = np.sqrt(sum((mm.t_factor(q) * d) ** 2 for q, d in zip(mm.QUANTITIES, (1.0, 2.0, 3.0))))
    assert row["theta_opt"] == 10.0
    assert row["theta_opt_ci_hi"] - row["theta_opt"] == pytest.approx(half)
    assert row["theta_opt_part_moment"] == pytest.approx(mm.t_factor("moment") * 3.0)


def test_meta_model_flies_in_still_air():
    row = mm.still_air_case("meta")
    assert row["valid"] and 85.0 < row["tip_distance_m"] < 98.0
    assert 35.0 < row["theta_opt"] < 46.0
