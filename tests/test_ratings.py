import math

import pandas as pd
import pytest

from src.ratings import grade, rate_players

COLS = ["id", "name", "team", "pos", "minutes", "xg", "xa", "xgc", "defcon90"]


def _df(rows):
    # 10번째 값은 실점(gc). 생략하면 0
    return pd.DataFrame([tuple(r) + (0,) * (10 - len(r)) for r in rows], columns=COLS + ["gc"])


def _filler(team, n=10, minutes=900):
    # 팀 경기 수를 고정하려는 다른 포지션 선수들 (출전분만 의미 있음)
    return [(900 + i, f"{team}{i}", team, "GKP", minutes, 0, 0, 0, 0) for i in range(n)]


def test_score_formula_attacker():
    rows = [(1, "Lo", "A", "FWD", 900, 1, 0, 0, 0),    # 90분당 0.1
            (2, "Mid", "B", "FWD", 900, 3, 0, 0, 0),   # 0.3
            (3, "Hi", "C", "FWD", 900, 5, 0, 0, 0)]    # 0.5
    rows += _filler("A") + _filler("B") + _filler("C")
    r = rate_players(_df(rows)).set_index("name")
    # 출전 비중은 셋 다 같음 → 동률은 모두 최상위 백분위 1. xG+xA 백분위 1/3, 2/3, 1
    share = 1.0
    assert r.loc["Hi", "score"] == round(100 * (0.6 * 1.0 + 0.4 * share))
    assert r.loc["Lo", "score"] == round(100 * (0.6 * (1 / 3) + 0.4 * share))


def test_defender_low_xgc_is_better():
    rows = [(1, "Leaky", "A", "DEF", 900, 0, 0, 20, 8.0),
            (2, "Tight", "B", "DEF", 900, 0, 0, 5, 8.0)]
    rows += _filler("A") + _filler("B")
    r = rate_players(_df(rows)).set_index("name")
    assert r.loc["Tight", "score"] > r.loc["Leaky", "score"]


def test_under_450_is_not_scored():
    rows = [(1, "Bench", "A", "MID", 300, 2, 2, 0, 0), (2, "Starter", "B", "MID", 900, 1, 1, 0, 0)]
    rows += _filler("A") + _filler("B")
    r = rate_players(_df(rows)).set_index("name")
    assert math.isnan(r.loc["Bench", "score"])
    assert r.loc["Bench", "grade"] == "출전 부족"
    assert r.loc["Starter", "grade"] in ("만족", "보통", "아쉬움")


def test_grade_bands():
    assert [grade(x) for x in (70, 69, 40, 39)] == ["만족", "보통", "보통", "아쉬움"]


def test_full_time_players_share_top_percentile():
    # 여러 골키퍼가 전 경기 출전으로 동률이면 모두 최상위 백분위를 받아야 한다(평균 순위로 깎이면 안 됨)
    rows = [(i, f"GK{i}", f"T{i}", "GKP", 900, 0, 0, 0, 0) for i in range(5)]
    rows += [(9, "Half", "T0", "GKP", 450, 0, 0, 0, 0)]
    r = rate_players(_df(rows)).set_index("name")
    assert r.loc["GK1", "score"] == 100
    assert r.loc["GK1", "grade"] == "만족"


def test_share_is_used_as_is_not_percentile():
    # 출전 비중 98%는 98점 만큼 반영돼야 한다 (전원 100% 근처라 백분위로 바꾸면 꼴찌가 됨)
    rows = [(i, f"GK{i}", f"T{i}", "GKP", 1260, 0, 0, 0, 0) for i in range(5)]
    rows += [(9, "Raya", "R", "GKP", 1239, 0, 0, 0, 0)] + [(90 + i, f"R{i}", "R", "DEF", 1260, 0, 0, 0, 0) for i in range(10)]
    r = rate_players(_df(rows)).set_index("name")
    share = 1239 / ((1239 + 10 * 1260) / 990 * 90)
    assert r.loc["Raya", "score"] == round(100 * (0.7 * 1.0 + 0.3 * share))  # 실점 방어 동률(0) → 백분위 1


def test_goalkeeper_scored_on_goals_prevented():
    # 전 경기 출전 골키퍼끼리: 기대실점보다 적게 실점할수록 높은 점수, 출전만 많다고 '만족'이 되지 않는다
    rows = [(i, f"GK{i}", f"T{i}", "GKP", 900, 0, 0, 10, 0, 10 + 2 * (i - 2)) for i in range(5)]  # 실점 6,8,10,12,14
    r = rate_players(_df(rows)).set_index("name")
    assert r.loc["GK0", "score"] == 100
    assert r.loc["GK4", "score"] == round(100 * (0.7 * 0.2 + 0.3 * 1.0))
    assert r.loc["GK4", "grade"] != "만족"


def test_defender_score_uses_adjusted_defcon_when_present():
    import pandas as pd
    from src.ratings import WEIGHTS
    assert "defcon90_adj" in WEIGHTS["DEF"] and "defcon90" not in WEIGHTS["DEF"]
