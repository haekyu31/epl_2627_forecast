import numpy as np
import pandas as pd
import pytest

from src.load import META, RAW, load_matches, load_remaining, load_team_map
from src.simulate import current_table, simulate_season
from src.strength import fit_strength


@pytest.fixture(scope="module")
def data():
    cur = load_matches(RAW / "epl_matches_2026-27.csv")
    rem = load_remaining(RAW / "fpl_fixtures_2026-12-10.json", load_team_map(META / "team_name_map.csv"))
    return cur, rem, fit_strength(cur)


def _m(rows):
    return pd.DataFrame(rows, columns=["home", "away", "hg", "ag"])


def test_current_table_tiebreak():
    # A, B, C 모두 승점 3. A 득실 +2(2-0), B 득실 +2(3-1), C 득실 +1
    played = _m([("A", "X", 2, 0), ("B", "Y", 3, 1), ("C", "Z", 1, 0)])
    t = current_table(played)
    assert t.loc["B", "rank"] == 1  # 득실차 같고 다득점 많음
    assert t.loc["A", "rank"] == 2
    assert t.loc["C", "rank"] == 3


def test_current_table_real(data):
    cur, _, _ = data
    t = current_table(cur)
    draws = (cur["hg"] == cur["ag"]).sum()
    assert t["played"].sum() == 280
    assert t["pts"].sum() == 3 * (140 - draws) + 2 * draws


def test_probabilities_sum(data):
    cur, rem, s = data
    r = simulate_season(s, cur, rem, n_sims=2000)
    assert r["p_title"].sum() == pytest.approx(1.0)
    assert r["p_top4"].sum() == pytest.approx(4.0)
    assert r["p_releg"].sum() == pytest.approx(3.0)
    rank_cols = [f"rank_{i}" for i in range(1, 21)]
    assert np.allclose(r[rank_cols].sum(axis=1), 1.0)


def test_seed_reproducible(data):
    cur, rem, s = data
    a = simulate_season(s, cur, rem, n_sims=500, seed=7)
    b = simulate_season(s, cur, rem, n_sims=500, seed=7)
    assert a["exp_pts"].equals(b["exp_pts"])


def test_exp_pts_at_least_current(data):
    cur, rem, s = data
    r = simulate_season(s, cur, rem, n_sims=500)
    assert (r["exp_pts"] >= r["cur_pts"]).all()


def _movement(r):
    ranks = np.arange(1, 21)
    P = r[[f"rank_{i}" for i in ranks]].to_numpy()
    return float(np.mean((P * np.abs(ranks - r["cur_rank"].to_numpy()[:, None])).sum(axis=1)))


def test_strength_sd_zero_matches_default(data):
    cur, rem, s = data
    a = simulate_season(s, cur, rem, n_sims=500)
    b = simulate_season(s, cur, rem, n_sims=500, strength_sd=0.0)
    assert a["exp_pts"].equals(b["exp_pts"])


def test_strength_sd_increases_movement(data):
    cur, rem, s = data
    calm = simulate_season(s, cur, rem, n_sims=3000)
    noisy = simulate_season(s, cur, rem, n_sims=3000, strength_sd=0.3)
    assert _movement(noisy) > _movement(calm)
    assert noisy["p_title"].max() < calm["p_title"].max()
