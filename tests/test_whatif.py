import pytest

from src.load import META, RAW, load_matches, load_remaining, load_team_map
from src.simulate import simulate_season
from src.strength import Strength, fit_strength
from src.whatif import boost


def _s():
    return Strength(attack={"A": 0.8, "B": 1.2}, defense={"A": 1.3, "B": 0.8}, home_goals=1.5, away_goals=1.2)


def test_boost_does_not_mutate():
    s = _s()
    boost(s, "A", "defense")
    assert s.defense["A"] == 1.3


def test_boost_caps_at_average():
    s = _s()
    assert boost(s, "A", "defense").defense["A"] == 1.0
    assert boost(s, "B", "defense").defense["B"] == 0.8
    assert boost(s, "A", "attack").attack["A"] == 1.0
    assert boost(s, "B", "attack").attack["B"] == 1.2


def test_boost_improves_points():
    cur = load_matches(RAW / "epl_matches_2026-27.csv")
    rem = load_remaining(RAW / "fpl_fixtures_2026-12-10.json", load_team_map(META / "team_name_map.csv"))
    s = fit_strength(cur)
    weakest = max(s.defense, key=s.defense.get)
    before = simulate_season(s, cur, rem, n_sims=1000).loc[weakest, "exp_pts"]
    after = simulate_season(boost(s, weakest, "defense"), cur, rem, n_sims=1000).loc[weakest, "exp_pts"]
    assert after >= before


def test_whatif_reports_changed_and_mean_rank():
    from src.whatif import whatif_all
    cur = load_matches(RAW / "epl_matches_2026-27.csv")
    rem = load_remaining(RAW / "fpl_fixtures_2026-12-10.json", load_team_map(META / "team_name_map.csv"))
    s = fit_strength(cur)
    strong = max(s.attack, key=s.attack.get)
    weak = min(s.attack, key=s.attack.get)
    w = whatif_all(s, cur, rem, {strong: ["FWD", "MID"], weak: ["FWD", "MID"]}, n_sims=300)
    assert w[strong]["changed"] is False
    assert w[weak]["changed"] is True
    assert "mean_rank" in w[weak]
