from src.calibrate import calibrate, model_movement
from src.load import RAW, load_matches


def test_model_movement_grows_with_sd():
    season = load_matches(RAW / "epl_matches_2024-25.csv")
    played, rem = season.iloc[:140], season.iloc[140:]
    assert model_movement(played, rem, 0.25, n_sims=1500) > model_movement(played, rem, 0.0, n_sims=1500)


def test_calibrate_picks_grid_value_closest_to_history():
    grid = [0.0, 0.1, 0.2]
    best, rows = calibrate(seasons=["2023-24", "2024-25"], grid=grid, n_sims=800)
    assert best in grid
    assert [r["sd"] for r in rows] == grid
    gaps = {r["sd"]: abs(r["model_mean_abs"] - r["actual_mean_abs"]) for r in rows}
    assert gaps[best] == min(gaps.values())
