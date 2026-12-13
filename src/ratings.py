"""선수 만족도 점수 (0~100). 실력 지표는 같은 포지션에서 450분 이상 뛴 리그 선수들과 비교한 백분위, 출전 비중은 비율 그대로 쓴다.

- FWD·MID: 90분당 xG+xA 백분위 60% + 출전 비중 40%
- DEF: 90분당 수비 기여 백분위 40% + 90분당 기대실점(낮을수록 좋음) 백분위 30% + 출전 비중 30%
- GKP: 90분당 실점 방어(기대실점 − 실제 실점) 백분위 70% + 출전 비중 30%
등급: 70점 이상 만족, 40~69점 보통, 40점 미만 아쉬움. 450분 미만은 '출전 부족'(점수 없음).
"""
import numpy as np
import pandas as pd

from src.load import minutes_share

MIN_MINUTES = 450
WEIGHTS = {
    "FWD": {"xgi90": 0.6, "share": 0.4},
    "MID": {"xgi90": 0.6, "share": 0.4},
    "DEF": {"defcon90_adj": 0.4, "xgc90_inv": 0.3, "share": 0.3},
    "GKP": {"prevented90": 0.7, "share": 0.3},
}


def grade(score) -> str:
    if score is None or (isinstance(score, float) and np.isnan(score)):
        return "출전 부족"
    if score >= 70:
        return "만족"
    if score >= 40:
        return "보통"
    return "아쉬움"


def rate_players(players: pd.DataFrame) -> pd.DataFrame:
    p = players.copy()
    p["share"] = minutes_share(p)
    mins = p["minutes"].where(p["minutes"] > 0)
    p["xgi90"] = (p["xg"].fillna(0) + p["xa"].fillna(0)) * 90 / mins
    p["xgc90_inv"] = -(p["xgc"].fillna(0) * 90 / mins)  # 기대실점은 낮을수록 좋으므로 부호를 뒤집는다
    # 실점 방어 = (기대실점 − 실제 실점) / 90분: 막기 어려운 슈팅을 얼마나 막았나. 선방 수는 상대 슈팅 수에 좌우돼 쓰지 않는다
    p["prevented90"] = (p["xgc"].fillna(0) - p["gc"].fillna(0)) * 90 / mins
    p["defcon90"] = p["defcon90"].fillna(0)
    # 수비 기여는 팀 수비 부담 보정값(src/defcon.py), 없으면(단위 테스트 등) 원래 값
    p["defcon90_adj"] = p["defcon90_adj"].fillna(0) if "defcon90_adj" in p else p["defcon90"]
    p["score"] = np.nan
    eligible = p["minutes"] >= MIN_MINUTES
    for pos, w in WEIGHTS.items():
        m = eligible & (p["pos"] == pos)
        if not m.any():
            continue
        # 실력 지표는 백분위, 출전 비중은 그대로(0~1) 쓴다: 주전은 대부분 100% 근처라 백분위로 바꾸면 98%가 하위권이 됨
        total = sum(weight * (p.loc[m, col].clip(0, 1) if col == "share" else p.loc[m, col].rank(pct=True, method="max"))
                    for col, weight in w.items())
        p.loc[m, "score"] = (100 * total).round()
    p["grade"] = [grade(s) for s in p["score"]]
    return p
