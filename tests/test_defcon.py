import pandas as pd
import pytest

from src.defcon import K, adjust_defcon, team_def_load


def _m():
    # A는 경기당 기대실점 2.0, B는 1.0 → 리그 평균 1.5
    return pd.DataFrame({"home": ["A", "B"], "away": ["B", "A"], "hxg": [1.0, 2.0], "axg": [2.0, 1.0]})


def test_team_def_load_is_xga_relative_to_league():
    load = team_def_load(_m())
    assert load["A"] == pytest.approx(2.0 / 1.5) and load["B"] == pytest.approx(1.0 / 1.5)


def test_adjust_defcon_discounts_busy_defences_partially():
    p = pd.DataFrame({"team": ["A", "B"], "defcon90": [10.0, 10.0]})
    out = adjust_defcon(p, _m())
    assert K == 0.4
    assert out.loc[0, "defcon90_adj"] == pytest.approx(10 / (2.0 / 1.5) ** 0.4)
    assert out.loc[0, "defcon90_adj"] < 10 < out.loc[1, "defcon90_adj"]  # 수비 바쁜 팀 할인, 한가한 팀 가산
    assert "defcon90_adj" not in p  # 원본은 그대로


def test_real_data_removes_team_bias():
    from src.load import META, RAW, load_matches, load_players, load_team_map
    p = load_players(RAW / "fpl_bootstrap-static_2026-12-10.json", load_team_map(META / "team_name_map.csv"))
    m = load_matches(RAW / "epl_matches_2026-27.csv")
    d = adjust_defcon(p, m)
    d = d[(d["pos"] == "DEF") & (d["minutes"] >= 450)]
    load = team_def_load(m)
    raw_corr = d.groupby("team")["defcon90"].mean().corr(load)
    adj_corr = d.groupby("team")["defcon90_adj"].mean().corr(load)
    assert raw_corr > 0.4 and abs(adj_corr) < 0.15
