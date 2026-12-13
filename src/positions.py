"""팀×포지션 보강 필요도 진단.

지표 (같은 포지션 20팀 안에서 z-점수, 가중 평균 — WEIGHTS: 생산성 40 · 결장 25 · 의존 20 · 나이 15):
- prod90: FWD·MID = (xG + xA) × 90 / 출전분 (낮을수록 보강 필요)
          GKP·DEF = 기대실점 × 90 / 출전분 (높을수록 보강 필요)
- top_share: 최다 출전 선수의 출전분 비중 (한 명 의존 → 필요↑)
- unavail_share: 현재 부상·불투명·징계(i/d/s) 선수의 출전분 비중 (필요↑)
- age_w: 출전분 가중 평균 나이 (필요↑)
"""
import numpy as np
import pandas as pd

POSITIONS = ["GKP", "DEF", "MID", "FWD"]
METRICS = ["prod90", "top_share", "unavail_share", "age_w"]
ATTACKING = {"MID", "FWD"}
# 1월 영입 목적에 맞춘 가중치: 승점에 바로 닿는 생산성 > 당장 빈자리(결장) > 한 명 의존 위험 > 장기 과제(나이)
WEIGHTS = {"prod90": 0.40, "unavail_share": 0.25, "top_share": 0.20, "age_w": 0.15}


def _agg(g: pd.DataFrame) -> pd.Series:
    m = g["minutes"].sum()
    if m <= 0:
        return pd.Series({k: np.nan for k in METRICS} | {"minutes": 0.0})
    pos = g["pos"].iloc[0]
    prod = (g["xg"].fillna(0) + g["xa"].fillna(0)).sum() if pos in ATTACKING else g["xgc"].fillna(0).sum()
    has_age = g["age"].notna() & (g["minutes"] > 0)
    age_w = (g.loc[has_age, "age"] * g.loc[has_age, "minutes"]).sum() / g.loc[has_age, "minutes"].sum() \
        if has_age.any() else np.nan
    return pd.Series({
        "prod90": prod * 90 / m,
        "top_share": g["minutes"].max() / m,
        "unavail_share": g.loc[g["status"].isin(["i", "d", "s"]), "minutes"].sum() / m,
        "age_w": age_w,
        "minutes": m,
    })


def _z(x: pd.Series) -> pd.Series:
    sd = x.std(ddof=0)
    return (x - x.mean()) / sd if sd > 0 else x * 0.0


def diagnose(players: pd.DataFrame) -> pd.DataFrame:
    teams = sorted(players["team"].dropna().unique())
    grid = pd.MultiIndex.from_product([teams, POSITIONS], names=["team", "pos"])
    d = players.groupby(["team", "pos"])[["pos", "minutes", "xg", "xa", "xgc", "age", "status"]] \
        .apply(_agg).reindex(grid)
    d["minutes"] = d["minutes"].fillna(0.0)
    d = d.reset_index()
    for col in METRICS:  # 출전 기록이 없는 칸은 같은 포지션 리그 중간값으로
        d[col] = d[col].fillna(d.groupby("pos")[col].transform("median"))
    parts = []
    for pos, g in d.groupby("pos"):
        sign = -1 if pos in ATTACKING else 1
        z = (WEIGHTS["prod90"] * sign * _z(g["prod90"]) + WEIGHTS["top_share"] * _z(g["top_share"])
             + WEIGHTS["unavail_share"] * _z(g["unavail_share"]) + WEIGHTS["age_w"] * _z(g["age_w"]))
        parts.append(z.rename("need"))
    d["need"] = pd.concat(parts).sort_index()
    return d[["team", "pos", *METRICS, "minutes", "need"]]


def league_avg(diag: pd.DataFrame) -> dict:
    """포지션별 리그 평균 지표."""
    return diag.groupby("pos")[METRICS].mean().to_dict(orient="index")


def top_needs(diag: pd.DataFrame, k: int = 2, exclude: tuple = ("GKP",)) -> dict[str, list[str]]:
    """보강 우선순위. 골키퍼는 선방 수가 상대 슈팅 수에 좌우돼 실력 지표로 쓰기 어려워 추천에서 뺀다."""
    d = diag[~diag["pos"].isin(exclude)]
    return {t: g.sort_values("need", ascending=False)["pos"].head(k).tolist() for t, g in d.groupby("team")}
