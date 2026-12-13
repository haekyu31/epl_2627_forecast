import math

import pytest

from src.load import RAW, load_matches
from src.strength import fit_strength


@pytest.fixture(scope="module")
def cur():
    return load_matches(RAW / "epl_matches_2026-27.csv")


@pytest.fixture(scope="module")
def prev():
    return load_matches(RAW / "epl_matches_2025-26.csv")


def test_strength_means_near_one(cur):
    s = fit_strength(cur)
    assert abs(sum(s.attack.values()) / 20 - 1) < 0.01
    assert abs(sum(s.defense.values()) / 20 - 1) < 0.01


def test_league_goal_rates_range(cur):
    s = fit_strength(cur)
    assert 0.5 < s.home_goals < 2.5
    assert 0.5 < s.away_goals < 2.5


def test_promoted_team_has_finite_strength(cur, prev):
    s = fit_strength(cur, prev)
    for t in ["Coventry", "Hull", "Ipswich"]:
        assert math.isfinite(s.attack[t]) and s.attack[t] > 0
        assert math.isfinite(s.defense[t]) and s.defense[t] > 0


def test_all_current_teams_only(cur, prev):
    s = fit_strength(cur, prev)
    teams = set(cur["home"]) | set(cur["away"])
    assert set(s.attack) == teams and set(s.defense) == teams
