"""The optimisation of Best et al. (1995) repeated with PyFly
(studies.best1995_reproduction, results/javelin/best1995_reproduction.csv)
against the values read from their Figs. 9-12 (data/best1995_optima.csv)."""

from pathlib import Path

import pandas as pd
import pytest

from pyfly.implements.javelin.studies import best1995_reproduction as study
from pyfly.implements.tables import load

RESULTS = Path(__file__).resolve().parents[2] / "results" / "javelin" / "best1995_reproduction.csv"


@pytest.fixture(scope="module")
def results():
    df = pd.read_csv(RESULTS, comment="#")
    return df[df["pitch_rate_optimised"]].set_index(["model", "v_n"])


def test_conditions_of_best_et_al():
    assert study.RELEASE_HEIGHT == 1.8 and study.SPEED_PER_DEGREE == 0.13
    assert set(study.MODELS) == {"best1995_a86", "best1995_n86", "best1995_a91", "best1995_a90"}


def test_results_cover_every_case(results):
    assert len(results) == len(study.MODELS) * len(study.SPEEDS)
    assert results["success"].all()


@pytest.mark.parametrize("model", ["best1995_a86", "best1995_a91", "best1995_a90"])
def test_optimum_at_30_mps_agrees_with_best(results, model):
    best = load("javelin", "best1995_optima").set_index(["model", "v_n"]).loc[(model, 30)]
    ours = results.loc[(model, 30.0)]
    assert ours["range_m"] == pytest.approx(best["range_m"], abs=1.5)
    assert ours["alpha_deg"] == pytest.approx(best["alpha_deg"], abs=1.0)
    assert ours["pitch_rate_deg_s"] == pytest.approx(best["pitch_rate_deg_s"], abs=2.0)
    if not best["theta_ambiguous"]:
        assert ours["theta_deg"] == pytest.approx(best["theta_deg"], abs=1.0)


def test_text_values_of_best_et_al(results):
    r = results["range_m"]
    # About 5.5 m per m/s near 30 m/s, about 11 m from 28 to 30 m/s, N86 about 3.5 m beyond A86.
    assert (r["best1995_a86", 32.0] - r["best1995_a86", 28.0]) / 4 == pytest.approx(5.5, abs=0.3)
    assert r["best1995_a86", 30.0] - r["best1995_a86", 28.0] == pytest.approx(11.0, abs=1.0)
    assert r["best1995_n86", 30.0] - r["best1995_a86", 30.0] == pytest.approx(3.5, abs=0.5)
    # The optimum of the men's A86 jumps to a nose-up angle of attack with a
    # nose-down pitch rate (Best: at V_N 26.9 m/s; at 28 m/s both peaks are about
    # equally high in PyFly); the women's javelins do not jump.
    a, q = results["alpha_deg"], results["pitch_rate_deg_s"]
    assert a["best1995_a86", 26.0] < 0 < a["best1995_a86", 30.0]
    assert q["best1995_a86", 26.0] > 0 > q["best1995_a86", 30.0]
    assert all(a["best1995_a91", v] < 0 for v in study.SPEEDS)
