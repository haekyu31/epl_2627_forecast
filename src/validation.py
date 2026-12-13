"""모델 검증(지난 3시즌): 각 시즌 14라운드(140경기)까지 + 전 시즌 25%로 지금과 같은 방식으로 예측해 실제와 비교.

결과는 data/processed/validation.json 에 따로 저장한다 (지난 시즌 기록이라 바뀌지 않음 → 본 시뮬 지문 밖).
실행: python -m src.validation
승점은 경기 결과로만 계산(2023-24 에버턴·노팅엄 승점 삭감 미반영).
"""
import json
from pathlib import Path

import pandas as pd

from src.load import RAW, load_matches
from src.simulate import current_table, simulate_season
from src.strength import fit_strength

ROOT = Path(__file__).resolve().parents[1]
VALIDATION_PATH = ROOT / "data" / "processed" / "validation.json"
SEASONS = [("2025-26", "2024-25"), ("2024-25", "2023-24"), ("2023-24", "2022-23")]
CUTOFF = 140
STRENGTH_SD = 0.15


def validate_season(cur: str, prev: str, n_sims: int = 10000, seed: int = 42) -> dict:
    season = load_matches(RAW / f"epl_matches_{cur}.csv")
    played, remaining = season.iloc[:CUTOFF], season.iloc[CUTOFF:]
    pred = simulate_season(fit_strength(played, load_matches(RAW / f"epl_matches_{prev}.csv")), played,
                           remaining[["home", "away"]], n_sims=n_sims, strength_sd=STRENGTH_SD, seed=seed)
    final = current_table(season)["rank"]
    table14 = current_table(played)["rank"].reindex(final.index)
    p = pred.reindex(final.index)
    order = p["mean_rank"].rank(method="first").astype(int)
    champ_pred, champ_act = order.idxmin(), final.idxmin()
    return {
        "season": cur,
        "champion_pred": champ_pred, "champion_actual": champ_act, "title_hit": bool(champ_pred == champ_act),
        "p_title_pred": round(float(p.loc[champ_pred, "p_title"]), 3),
        "p_title_actual": round(float(p.loc[champ_act, "p_title"]), 3),
        "top4_hit": len(set(order.nsmallest(4).index) & set(final.nsmallest(4).index)),
        "releg_hit": len(set(order.nlargest(3).index) & set(final.nlargest(3).index)),
        "exact": int((order == final).sum()),
        "off3": int(((order - final).abs() >= 3).sum()),
        "mae": round(float((order - final).abs().mean()), 1),
        "mae_table": round(float((table14 - final).abs().mean()), 1),
    }


def load_validation(path=VALIDATION_PATH) -> list | None:
    path = Path(path)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


if __name__ == "__main__":
    rows = [validate_season(c, p) for c, p in SEASONS]
    VALIDATION_PATH.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in rows:
        print(r)
