import pandas as pd

from src.availability import availability, suspension_games

FIX = pd.DataFrame({"home": ["Fulham", "Liverpool", "Fulham"], "away": ["X", "Fulham", "Y"],
                    "kickoff": pd.to_datetime(["2026-12-12T15:00Z", "2026-12-19T15:00Z", "2026-12-26T15:00Z"])})


def test_available_and_doubtful_have_no_badge():
    assert availability("a", "", 0) is None
    assert availability("d", "Ankle injury - 75% chance of playing", 0) is None  # 불투명·출전 확률은 표시 안 함


def test_injury_badge_has_no_return_date():
    assert availability("i", "Hamstring injury - Expected back 2 Jan", 0) == {"kind": "i", "label": "부상"}


def test_suspension_counts_remaining_games_before_return():
    # 'Suspended until 19 Dec' = 19일 경기부터 출전 가능 → 그 전 팀 경기(12/12) 1경기 결장
    assert suspension_games("Suspended until 19 Dec", "Fulham", FIX) == 1
    assert availability("s", "Suspended until 19 Dec", 1) == {"kind": "s", "label": "징계 · 1경기"}
    assert availability("s", "Suspended", None) == {"kind": "s", "label": "징계"}
