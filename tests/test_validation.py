import json

from src.validation import SEASONS, load_validation, validate_season


def test_seasons_are_last_three_newest_first():
    assert SEASONS == [("2025-26", "2024-25"), ("2024-25", "2023-24"), ("2023-24", "2022-23")]


def test_validate_season_summary():
    r = validate_season("2023-24", "2022-23", n_sims=300)
    assert r["season"] == "2023-24" and r["champion_actual"] == "Man City"
    assert r["title_hit"] == (r["champion_pred"] == "Man City")
    assert 0 <= r["top4_hit"] <= 4 and r["releg_hit"] == 3
    assert 0 <= r["exact"] <= 20 and r["off3"] >= 0 and r["mae"] > 0 and r["mae_table"] > 0


def test_load_validation_missing_file_returns_none(tmp_path):
    assert load_validation(tmp_path / "none.json") is None
    p = tmp_path / "v.json"
    p.write_text(json.dumps([{"season": "2025-26"}]), encoding="utf-8")
    assert load_validation(p) == [{"season": "2025-26"}]
