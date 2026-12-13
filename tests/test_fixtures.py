import numpy as np
import pandas as pd
import pytest

from src.fixtures import boxing_day, kst_label, predict_matches
from src.load import META, RAW, load_matches, load_remaining, load_team_map
from src.strength import Strength, fit_strength


@pytest.fixture(scope="module")
def real():
    cur = load_matches(RAW / "epl_matches_2026-27.csv")
    rem = load_remaining(RAW / "fpl_fixtures_2026-12-10.json", load_team_map(META / "team_name_map.csv"))
    return fit_strength(cur), rem


def _fx(rows):
    return pd.DataFrame(rows, columns=["home", "away"])


def test_probs_sum_to_one(real):
    s, rem = real
    p = predict_matches(s, rem.head(20), n_sims=2000, strength_sd=0.15)
    assert np.allclose(p[["p_home", "p_draw", "p_away"]].sum(axis=1), 1.0)


def test_strong_home_favoured():
    s = Strength(attack={"A": 1.5, "B": 0.7}, defense={"A": 0.7, "B": 1.4})
    p = predict_matches(s, _fx([("A", "B")]), n_sims=4000).iloc[0]
    assert p["p_home"] > p["p_away"]
    assert p["score_home"] > p["score_away"]


def test_home_advantage_equal_teams():
    s = Strength(attack={"A": 1.0, "B": 1.0}, defense={"A": 1.0, "B": 1.0}, home_goals=1.5, away_goals=1.2)
    p = predict_matches(s, _fx([("A", "B")]), n_sims=20000).iloc[0]
    assert p["p_home"] > p["p_away"]


def test_same_seed_same_result(real):
    s, rem = real
    a = predict_matches(s, rem.head(10), n_sims=1000, seed=7, strength_sd=0.15)
    b = predict_matches(s, rem.head(10), n_sims=1000, seed=7, strength_sd=0.15)
    pd.testing.assert_frame_equal(a, b)


def test_kst_label_crosses_midnight():
    assert kst_label(pd.Timestamp("2026-12-26T20:00Z")) == "12/27 (일) 05:00"


def test_kst_label_handles_missing():
    assert kst_label(pd.NaT) == "미정"


def test_boxing_day_counts_match_fpl(real):
    s, rem = real
    bd = boxing_day(s, rem, n_sims=500, strength_sd=0.15)
    assert bd["rounds"] == [16, 20]
    window = rem[rem["event"].between(16, 20)]
    for team in set(window["home"]) | set(window["away"]):
        want = ((window["home"] == team) | (window["away"] == team)).sum()
        got = sum(team in (m["home"], m["away"]) for m in bd["matches"])
        assert got == want, team


def test_exp_pts_formula(real):
    s, rem = real
    bd = boxing_day(s, rem, n_sims=500, strength_sd=0.15)
    team = "Arsenal"
    pts = sum(3 * m["p_home"] + m["p_draw"] if m["home"] == team else 3 * m["p_away"] + m["p_draw"]
              for m in bd["matches"] if team in (m["home"], m["away"]))
    assert bd["exp_pts"][team] == pytest.approx(pts, abs=0.1)


def test_boxing_day_missing_kickoff_sorted_last(real):
    s, rem = real
    rem = rem.copy()
    i = rem.index[rem["event"] == 16][0]
    rem.loc[i, "kickoff"] = pd.NaT
    bd = boxing_day(s, rem, n_sims=200)
    assert bd["matches"][-1]["kickoff"] == "미정"
