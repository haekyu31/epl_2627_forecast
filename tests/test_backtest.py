from src.backtest import backtest_2526


def test_backtest_keys_and_range():
    r = backtest_2526(n_sims=500)
    assert set(r) == {"spearman", "mae_rank", "naive_spearman"}
    assert -1 <= r["spearman"] <= 1 and -1 <= r["naive_spearman"] <= 1
    assert r["mae_rank"] >= 0
