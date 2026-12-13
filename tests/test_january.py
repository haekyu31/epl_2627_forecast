import pytest

from src.january import january_effect


@pytest.fixture(scope="module")
def j():
    return january_effect()


def test_signings_found_for_epl_teams_only(j):
    teams = {t["team"]: t for t in j["teams"]}
    assert len(teams) == 20                      # 2025-26 리그 20팀
    assert "Coventry" not in teams               # 당시 2부 팀은 제외
    assert {s["name"] for s in teams["Man City"]["signings"]} == {"Guéhi", "Semenyo"}
    assert len(teams["Tottenham"]["signings"]) == 2  # FPL 'Spurs' → football-data 'Tottenham'
    assert teams["Chelsea"]["signings"] == []


def test_before_after_numbers(j):
    t = {t["team"]: t for t in j["teams"]}["Bournemouth"]
    assert (t["rank_deadline"], t["rank_final"]) == (12, 6)
    assert t["ppg_pre"] == pytest.approx(1.38, abs=0.01)
    assert t["ppg_post"] == pytest.approx(1.71, abs=0.01)


def test_summary_compares_groups(j):
    sm = j["summary"]
    assert sm["n_signed"] == 10 and sm["n_unsigned"] == 10
    assert sm["d_ppg_signed"] == pytest.approx(-0.05, abs=0.01)
    assert sm["d_ppg_unsigned"] == pytest.approx(0.03, abs=0.01)
    assert sm["n_pre"] == 240 and sm["n_post"] == 140
