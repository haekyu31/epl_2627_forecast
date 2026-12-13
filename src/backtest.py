"""모델 검증: 2025-26 시즌 앞 140경기로 나머지 240경기를 예측해 실제 최종 순위와 비교."""
import numpy as np
from scipy.stats import spearmanr

from src.load import RAW, load_matches
from src.simulate import current_table, simulate_season
from src.strength import fit_strength


def backtest_2526(n_sims: int = 10000, cutoff: int = 140, strength_sd: float = 0.0) -> dict:
    season = load_matches(RAW / "epl_matches_2025-26.csv")
    played, remaining = season.iloc[:cutoff], season.iloc[cutoff:]
    pred = simulate_season(fit_strength(played), played, remaining[["home", "away"]], n_sims=n_sims,
                           strength_sd=strength_sd)
    final = current_table(season)["rank"]
    mid = current_table(played)["rank"].reindex(final.index)
    pred = pred.reindex(final.index)
    return {
        "spearman": float(spearmanr(pred["mean_rank"], final).statistic),
        "mae_rank": float(np.abs(pred["median_rank"] - final).mean()),
        "naive_spearman": float(spearmanr(mid, final).statistic),
    }
