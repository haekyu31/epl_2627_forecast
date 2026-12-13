import pytest

from src.history import SEASONS, history_all, rank_movement
from src.load import RAW, load_matches


def test_rank_movement_2024_25():
    m = rank_movement(load_matches(RAW / "epl_matches_2024-25.csv"))
    assert m["season"] is None or isinstance(m["season"], str)
    assert m["leader"] == "Liverpool" and m["champion"] == "Liverpool" and m["leader_won"] is True
    assert m["top4_kept"] == 4
    assert m["n_5plus"] == 4
    assert m["best_climber"] == {"team": "Newcastle", "change": 7}
    assert m["worst_faller"] == {"team": "Tottenham", "change": -7}
    assert m["mean_abs"] == pytest.approx(2.2, abs=0.05)


def test_history_all_summary():
    h = history_all()
    assert [s["season"] for s in h["seasons"]] == SEASONS
    assert h["summary"]["leader_won"] == 2
    assert h["summary"]["mean_abs"] == pytest.approx(2.1, abs=0.05)
    assert 0 <= h["summary"]["top4_kept"] <= 4
