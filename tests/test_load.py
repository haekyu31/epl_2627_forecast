import pandas as pd
import pytest

from src.load import META, RAW, load_matches, load_players, load_remaining, load_team_map


@pytest.fixture(scope="module")
def team_map():
    return load_team_map(META / "team_name_map.csv")


@pytest.fixture(scope="module")
def cur():
    return load_matches(RAW / "epl_matches_2026-27.csv")


def test_matches_2627_shape(cur):
    assert len(cur) == 140
    assert cur["hxg"].isna().sum() == 0
    assert cur.iloc[0]["home"] == "Arsenal"
    assert cur.iloc[0]["date"] == pd.Timestamp("2026-08-21")


def test_matches_2526_no_xg():
    prev = load_matches(RAW / "epl_matches_2025-26.csv")
    assert len(prev) == 380
    assert prev["hxg"].isna().all()


def test_remaining_count(cur, team_map):
    rem = load_remaining(RAW / "fpl_fixtures_2026-12-10.json", team_map)
    teams = set(cur["home"]) | set(cur["away"])
    assert len(rem) == 240
    assert set(rem["home"]) <= teams and set(rem["away"]) <= teams


def test_played_and_remaining_disjoint(cur, team_map):
    rem = load_remaining(RAW / "fpl_fixtures_2026-12-10.json", team_map)
    played = set(zip(cur["home"], cur["away"]))
    remaining = set(zip(rem["home"], rem["away"]))
    assert not played & remaining
    assert len(played) + len(remaining) == 380


def test_player_numeric_fields(team_map):
    p = load_players(RAW / "fpl_bootstrap-static_2026-12-10.json", team_map)
    for col in ["xg", "xa", "xgc", "age"]:
        assert pd.api.types.is_float_dtype(p[col]), col
    assert "u" not in set(p["status"])
    assert len(p) == 573
    assert set(p["pos"]) == {"GKP", "DEF", "MID", "FWD"}


def test_check_fixtures_rejects_overlap_and_gaps():
    from src.load import check_fixtures
    played = pd.DataFrame({"home": ["A", "B"], "away": ["B", "A"]})
    check_fixtures(played, pd.DataFrame({"home": [], "away": []}), total=2)  # 정상
    with pytest.raises(ValueError):
        check_fixtures(played, pd.DataFrame({"home": ["A"], "away": ["B"]}), total=3)  # 중복
    with pytest.raises(ValueError):
        check_fixtures(played.iloc[:1], pd.DataFrame({"home": [], "away": []}), total=2)  # 누락


def test_contrast_ratio_known():
    from src.load import contrast_ratio
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21.0)
    assert contrast_ratio("#FFFFFF", "#FFFFFF") == pytest.approx(1.0)


def test_team_colors_complete_and_readable():
    import re
    from src.load import contrast_ratio, load_team_colors
    colors = load_team_colors(META / "team_name_map.csv")
    assert len(colors) == 20
    for team, c in colors.items():
        assert re.fullmatch(r"#[0-9A-F]{6}", c["color"]) and re.fullmatch(r"#[0-9A-F]{6}", c["text_color"]), team
        assert contrast_ratio(c["color"], c["text_color"]) >= 4.5, team
        assert len(c["short"]) == 3


def test_remaining_has_utc_kickoff(team_map):
    rem = load_remaining(RAW / "fpl_fixtures_2026-12-10.json", team_map)
    assert "kickoff" in rem
    assert str(rem["kickoff"].dt.tz) == "UTC"
