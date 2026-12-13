import pandas as pd
import pytest

from src.history import boxing_history, window_ppg
from src.load import RAW, load_matches
from src.simulate import boxing_odds, simulate_season


def _m(rows):
    return pd.DataFrame(rows, columns=["date", "home", "away", "hg", "ag"]).assign(
        date=lambda d: pd.to_datetime(d["date"]), hxg=float("nan"), axg=float("nan"))


def test_window_ppg_counts_only_dec20_to_jan5():
    m = _m([("2024-12-19", "A", "B", 1, 0),   # 구간 밖
            ("2024-12-20", "A", "B", 1, 0),   # A 승
            ("2025-01-05", "B", "A", 1, 1),   # 무
            ("2025-01-06", "B", "A", 3, 0)])  # 구간 밖
    w = window_ppg(m, 2024)
    assert w["A"] == pytest.approx(2.0) and w["B"] == pytest.approx(0.5)


def test_boxing_history_real_seasons():
    h = boxing_history()
    assert len(h["seasons"]) == 5
    champs = [s["champ_ppg"] for s in h["seasons"]]
    assert h["summary"]["champ_ppg_min"] == min(champs)
    assert all(1 <= s["champ_window_rank"] <= 20 for s in h["seasons"])


@pytest.fixture(scope="module")
def real():
    from src.load import load_remaining, load_team_map, META
    from src.strength import fit_strength
    tm = load_team_map(META / "team_name_map.csv")
    cur = load_matches(RAW / "epl_matches_2026-27.csv")
    rem = load_remaining(RAW / "fpl_fixtures_2026-12-10.json", tm)
    prev = load_matches(RAW / "epl_matches_2025-26.csv")
    return cur, rem, fit_strength(cur, prev)


def test_boxing_odds_consistent_with_table(real):
    cur, rem, s = real
    tab = simulate_season(s, cur, rem, n_sims=400, strength_sd=0.15)
    odds = boxing_odds(s, cur, rem, n_sims=400, strength_sd=0.15)
    for team, o in odds.items():
        assert sum(b["share"] for b in o["buckets"]) == pytest.approx(1.0, abs=1e-6)
        # 구간 승점별 우승 확률을 비중으로 가중 평균하면 순위표 우승 확률과 같아야 한다 (같은 난수)
        assert sum(b["share"] * b["p_title"] for b in o["buckets"]) == pytest.approx(tab.loc[team, "p_title"], abs=1e-6)
        assert [b["label"] for b in o["buckets"]] == ["5점 이하", "6~8점", "9~11점", "12점 이상"]


def test_after_boxing_story_real_seasons():
    from src.boxing_story import after_boxing_story
    s = after_boxing_story()
    rows = {r["season"]: r for r in s["seasons"]}
    assert rows["2021-22"]["leader"] == "Man City" and rows["2021-22"]["kept"]
    r = rows["2022-23"]  # 아스널이 박싱데이 직후 1위, 맨시티 역전 우승
    assert r["leader"] == "Arsenal" and r["champion"] == "Man City" and not r["kept"]
    assert r["champ_rank_after"] == 2 and r["gap_after"] > 0
    assert rows["2023-24"]["champ_rank_after"] == 3
    assert s["summary"] == {"n": 5, "kept": 3}
    assert rows["2021-22"]["gap_after"] == 0
