import pytest

from src.key_players import key_players


@pytest.fixture(scope="module")
def kp():
    return key_players()


def test_all_teams_have_three_key_players_sorted_by_points(kp):
    assert len(kp) == 20
    for team, d in kp.items():
        pts = [p["points"] for p in d["key"]]
        assert len(pts) == 3 and pts == sorted(pts, reverse=True), team


def test_under_players_are_attackers_with_enough_minutes_and_big_gap(kp):
    for d in kp.values():
        assert len(d["under"]) <= 2
        for p in d["under"]:
            assert p["pos"] in ("MID", "FWD") and p["minutes"] >= 450 and p["gap"] <= -1.0


def test_fulham_worst_is_gonzalo(kp):
    u = kp["Fulham"]["under"]
    assert u[0]["name"] == "Gonzalo" and u[0]["gap"] == pytest.approx(-3.84, abs=0.01)
    assert (u[0]["goals"], u[0]["assists"]) == (1, 0)


def test_team_without_underperformers_has_empty_list(kp):
    assert kp["Aston Villa"]["under"] == []
