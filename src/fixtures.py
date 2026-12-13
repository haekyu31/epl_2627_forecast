"""경기별 결과 예측과 박싱데이 구간(16~20R) 카드 데이터."""
from collections import Counter

import numpy as np
import pandas as pd

from src.simulate import sample_goals
from src.strength import Strength

WEEKDAY_KO = "월화수목금토일"


def predict_matches(s: Strength, fixtures: pd.DataFrame, n_sims: int = 10000, seed: int = 42,
                    strength_sd: float = 0.0) -> pd.DataFrame:
    """순위 시뮬레이션과 같은 방식(포아송 + 전력 불확실성)으로 경기별 승·무·패 확률."""
    rng = np.random.default_rng(seed)
    gh, ga = sample_goals(s, fixtures["home"].tolist(), fixtures["away"].tolist(), n_sims, rng, strength_sd)
    out = fixtures.copy()
    out["p_home"] = (gh > ga).mean(axis=0)
    out["p_draw"] = (gh == ga).mean(axis=0)
    out["p_away"] = (gh < ga).mean(axis=0)
    out["xg_home"] = gh.mean(axis=0)
    out["xg_away"] = ga.mean(axis=0)
    modes = [Counter(zip(gh[:, j], ga[:, j])).most_common(1)[0][0] for j in range(gh.shape[1])]
    out["score_home"] = [int(h) for h, _ in modes]
    out["score_away"] = [int(a) for _, a in modes]
    return out


def kst_label(ts) -> str:
    """UTC 시각 → '12/27 (일) 05:00' (한국 시간). 없으면 '미정'."""
    if ts is None or pd.isna(ts):
        return "미정"
    k = pd.Timestamp(ts).tz_convert("Asia/Seoul")
    return f"{k.month}/{k.day} ({WEEKDAY_KO[k.weekday()]}) {k:%H:%M}"


def boxing_day(s: Strength, remaining: pd.DataFrame, n_sims: int = 10000, strength_sd: float = 0.0,
               rounds: tuple = (16, 20), seed: int = 42) -> dict:
    win = remaining[remaining["event"].between(*rounds)]
    win = win.assign(_na=win["kickoff"].isna()).sort_values(["_na", "kickoff", "event"], kind="stable")
    p = predict_matches(s, win, n_sims=n_sims, seed=seed, strength_sd=strength_sd)
    matches, exp_pts = [], {}
    for r in p.itertuples():
        matches.append({"event": int(r.event), "kickoff": kst_label(r.kickoff), "home": r.home, "away": r.away,
                        "p_home": round(float(r.p_home), 4), "p_draw": round(float(r.p_draw), 4),
                        "p_away": round(float(r.p_away), 4), "xg_home": round(float(r.xg_home), 1),
                        "xg_away": round(float(r.xg_away), 1), "score": [r.score_home, r.score_away]})
        exp_pts[r.home] = exp_pts.get(r.home, 0.0) + 3 * r.p_home + r.p_draw
        exp_pts[r.away] = exp_pts.get(r.away, 0.0) + 3 * r.p_away + r.p_draw
    return {"rounds": list(rounds), "matches": matches, "exp_pts": {t: round(v, 1) for t, v in exp_pts.items()}}
