"""전력 불확실성(strength_sd) 보정.

과거 시즌마다 14라운드(앞 140경기) 시점에서 모델을 돌려 '예상 평균 순위 변동'을 구하고,
실제 14라운드→최종 평균 변동과 가장 가까워지는 sd를 고른다.
"""
import numpy as np

from src.history import CUTOFF, SEASONS, rank_movement
from src.load import RAW, load_matches
from src.simulate import simulate_season
from src.strength import fit_strength

GRID = [0.0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3]


def model_movement(played, remaining, sd: float, n_sims: int = 4000) -> float:
    """모델이 예상하는 팀당 평균 |현재 순위 − 최종 순위|."""
    r = simulate_season(fit_strength(played), played, remaining[["home", "away"]], n_sims=n_sims, strength_sd=sd)
    ranks = np.arange(1, 21)
    P = r[[f"rank_{i}" for i in ranks]].to_numpy()
    return float(np.mean((P * np.abs(ranks - r["cur_rank"].to_numpy()[:, None])).sum(axis=1)))


def calibrate(seasons: list[str] = SEASONS, grid: list[float] = GRID, n_sims: int = 4000):
    data = []
    for s in seasons:
        season = load_matches(RAW / f"epl_matches_{s}.csv")
        data.append((season.iloc[:CUTOFF], season.iloc[CUTOFF:], rank_movement(season)["mean_abs"]))
    actual = float(np.mean([a for _, _, a in data]))
    rows = []
    for sd in grid:
        model = float(np.mean([model_movement(p, r, sd, n_sims) for p, r, _ in data]))
        rows.append({"sd": sd, "model_mean_abs": round(model, 3), "actual_mean_abs": round(actual, 3)})
    best = min(rows, key=lambda r: abs(r["model_mean_abs"] - r["actual_mean_abs"]))["sd"]
    return best, rows
