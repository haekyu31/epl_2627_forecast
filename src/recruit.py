"""팀별 영입 후보(FPL 안의 EPL 선수)와 영입 시 예상 순위.

- 대상: 보강 1순위 포지션. 후보는 다른 팀, 같은 포지션, 450분 이상, status 'a'.
- MID·FWD(선수 단위): 팀 공격 생산량 T = 팀 xG+xA 합 / 팀 경기 수.
  영입 선수가 경기 시간의 SHARE(80%)를 뛰며 '밀려날 선수'(같은 포지션 450분+ 중 90분당 xG+xA 최저)를 대신한다.
  새 공격력 = 공격력 × (T + SHARE × (영입 − 밀려날)) / T. 효과는 21R(1월 이후)부터.
- DEF·GKP(근사): 후보만 수비 지표(DEF 팀 맞춤 점수 — def_fit_score, GKP 90분당 선방)로 고르고, 순위는 수비 배율을
  리그 평균(1.0)까지 올린다는 what-if 가정을 21R부터 같은 기준·같은 난수로 계산한 값.
"""
import pandas as pd

from src.load import minutes_share
from src.simulate import simulate_season
from src.strength import Strength
from src.whatif import LINE_OF, boost

SHARE = 0.8
MIN_MINUTES = 450
FROM_EVENT = 21
N_POOL = 10
ATTACKING = {"MID", "FWD"}
DEF_METRIC = {"DEF": "defcon90_adj", "GKP": "saves90"}  # DEF는 팀 수비 부담 보정값(src/defcon.py)
MID_BLEND = {"attack": 0.7, "defense": 0.3}  # 미드필드 후보 점수: 같은 포지션 백분위로 공격 70 + 수비 기여 30
MIN_STARTS90 = 0.5  # 공격·미드 후보: 90분당 선발 0.5 미만(교체 위주로 수치가 부풀 수 있음)은 제외


def move_likelihood(share: float) -> str:
    """이적 가능성(추정): 계약·몸값 정보가 없어 팀 내 출전 비중으로만 판단. 붙박이 주전일수록 팀이 안 판다고 본다."""
    if share >= 0.8:
        return "낮음"
    if share >= 0.5:
        return "보통"
    return "높음"


def _xgi90(df: pd.DataFrame) -> pd.Series:
    return (df["xg"].fillna(0) + df["xa"].fillna(0)) * 90 / df["minutes"]


def candidates(players: pd.DataFrame, team: str, pos: str, k: int = 3, team_xga: dict | None = None) -> pd.DataFrame:
    players = players.assign(share=minutes_share(players))
    c = players[(players["team"] != team) & (players["pos"] == pos) &
                (players["minutes"] >= MIN_MINUTES) & (players["status"] == "a") &
                (players["share"].round(2) < 0.8)].copy()  # 붙박이 주전(이적 가능성 '낮음')은 데려오기 어려워 제외
    if pos in ATTACKING and "starts" in c:
        c = c[c["starts"].fillna(0) * 90 / c["minutes"] >= MIN_STARTS90]
    c["xgi90"] = _xgi90(c)
    if pos == "DEF" and team_xga and "xgc" in players:
        c["metric"] = def_fit_score(players, team, team_xga).reindex(c.index)
        return c.sort_values(["metric", "minutes"], ascending=False).head(k)
    if pos == "MID":
        c["metric"] = mid_score(players).reindex(c.index)
        return c.sort_values(["metric", "minutes"], ascending=False).head(k)
    metric = "xgi90" if pos in ATTACKING else DEF_METRIC[pos]
    if metric not in c:  # 보정 열이 없으면(단위 테스트 등) 원래 지표
        metric = metric.replace("_adj", "")
    c["metric"] = c[metric].fillna(0)
    return c.sort_values(["metric", "minutes"], ascending=False).head(k)


def mid_score(players: pd.DataFrame) -> pd.Series:
    """미드필더 후보 점수(0~100): 같은 포지션 450분+ 선수 중 90분당 xG+xA 백분위 70% + 보정 수비 기여 백분위 30%."""
    pool = players[(players["pos"] == "MID") & (players["minutes"] >= MIN_MINUTES)]
    dcol = "defcon90_adj" if "defcon90_adj" in pool else "defcon90"
    att = _xgi90(pool).rank(pct=True)
    dfn = pool[dcol].fillna(0).rank(pct=True)
    return (100 * (MID_BLEND["attack"] * att + MID_BLEND["defense"] * dfn)).round(1)


def def_fit_score(players: pd.DataFrame, team: str, team_xga: dict) -> pd.Series:
    """수비수 팀 맞춤 점수(0~100). 같은 포지션 450분+ 백분위로 두 지표를 팀 약점에 맞춰 섞는다.
    - 수비 기여형: 보정 수비 기여 — 팀 수비수 평균 수비 기여가 리그에서 낮을수록 비중↑
    - 실점 억제형: 뛸 때 팀 기대실점 ÷ 그 팀 경기당 기대실점(낮을수록 좋음) — 팀 기대실점이 높을수록 비중↑"""
    xga = pd.Series(team_xga, dtype=float)
    pool = players[(players["pos"] == "DEF") & (players["minutes"] >= MIN_MINUTES)].copy()
    dcol = "defcon90_adj" if "defcon90_adj" in pool else "defcon90"
    pool["xgc_rel"] = (pool["xgc"].fillna(0) * 90 / pool["minutes"]) / pool["team"].map(xga)
    p_def = pool[dcol].fillna(0).rank(pct=True)
    p_xgc = (-pool["xgc_rel"]).rank(pct=True)
    t_def = pool.groupby("team")[dcol].mean().rank(pct=True)
    w_def, w_xgc = 1 - float(t_def.get(team, 0.5)), float(xga.rank(pct=True).get(team, 0.5))
    tot = w_def + w_xgc or 1.0
    return (100 * (w_def * p_def + w_xgc * p_xgc) / tot).round(1)


def replaced_player(players: pd.DataFrame, team: str, pos: str) -> dict | None:
    own = players[(players["team"] == team) & (players["pos"] == pos) & (players["minutes"] >= MIN_MINUTES)]
    if own.empty:
        return None
    x = _xgi90(own)
    i = x.idxmin()
    return {"id": int(own.loc[i, "id"]), "name": own.loc[i, "name"], "xgi90": float(x[i])}


def attack_after(s: Strength, players: pd.DataFrame, team: str, pos: str, cand_xgi90: float) -> float:
    own = players[players["team"] == team]
    games = own["minutes"].sum() / 990
    total = (own["xg"].fillna(0) + own["xa"].fillna(0)).sum() / games
    rep = replaced_player(players, team, pos)
    if rep is None:
        league = players[(players["pos"] == pos) & (players["minutes"] >= MIN_MINUTES)]
        rep_x = float(_xgi90(league).quantile(0.25))
    else:
        rep_x = rep["xgi90"]
    return s.attack[team] * (total + SHARE * (cand_xgi90 - rep_x)) / total


def _summary(r) -> dict:
    return {"mean_rank": round(float(r["mean_rank"]), 2), "exp_pts": round(float(r["exp_pts"]), 1),
            "p_top4": round(float(r["p_top4"]), 4), "p_releg": round(float(r["p_releg"]), 4)}


def _record(c, extra: dict) -> dict:
    return {"id": int(c["id"]), "name": c["name"], "team": c["team"], "pos": c["pos"],
            "metric": round(float(c["metric"]), 2), "share": round(float(c["share"]), 2),
            "move": move_likelihood(round(float(c["share"]), 2))} | extra


def recruits_all(s: Strength, played, remaining, players: pd.DataFrame, needs: dict,
                 n_sims: int = 10000, strength_sd: float = 0.0, seed: int = 42) -> dict:
    """팀별 보강 1순위 포지션의 추천 후보. 2순위 이하 포지션도 같은 방식으로 계산해 'others'에 담는다."""
    sim = lambda st: simulate_season(s, played, remaining, n_sims=n_sims, seed=seed, strength_sd=strength_sd,
                                     s_after=st, from_event=FROM_EVENT)
    base_all = sim(s)  # 같은 seed·같은 구간 분할로 기준을 한 번 계산 (모든 팀 공통)
    team_xga = None
    if {"hxg", "axg"} <= set(played.columns):  # 팀 경기당 기대실점 (수비 후보 팀 맞춤 점수용)
        team_xga = pd.concat([played.assign(t=played["home"], x=played["axg"]),
                              played.assign(t=played["away"], x=played["hxg"])]).groupby("t")["x"].mean().to_dict()

    def entry_for(team: str, pos: str) -> dict:
        base = _summary(base_all.loc[team])
        entry = {"pos": pos, "line": LINE_OF[pos], "base": base, "replaced": None, "list": []}
        if pos not in ATTACKING:
            boosted = boost(s, team, LINE_OF[pos])
            changed = boosted.defense[team] != s.defense[team]
            approx = _summary(sim(boosted).loc[team]) if changed else dict(base)
            d_pts = max(round(approx["exp_pts"] - base["exp_pts"], 1), 0.0) if changed else 0
            return entry | {"mode": "approx", "changed": bool(changed),
                            "list": [_record(c, approx | {"d_pts": d_pts}) for _, c in candidates(players, team, pos, team_xga=team_xga).iterrows()]}
        entry |= {"mode": "player", "changed": True, "replaced": replaced_player(players, team, pos)}
        rows = []
        for _, c in candidates(players, team, pos, k=N_POOL).iterrows():
            att = attack_after(s, players, team, pos, float(c["xgi90"]))
            if att <= s.attack[team]:
                continue
            r = _summary(sim(s.copy_with(attack={**s.attack, team: att})).loc[team])
            d_pts = round(r["exp_pts"] - base["exp_pts"], 1)
            if d_pts > 0:
                rows.append(_record(c, r | {"d_pts": d_pts}))
        # 공격: 승점 효과 순 / 미드필드: 후보 점수(공격 70·수비 30) 순 — 승점 효과는 xG+xA로만 계산
        key = (lambda x: -x["metric"]) if pos == "MID" else (lambda x: -x["d_pts"])
        entry["list"] = sorted(rows, key=key)[:3]
        return entry

    return {team: entry_for(team, pos_list[0]) | {"others": {p: entry_for(team, p) for p in pos_list[1:]}}
            for team, pos_list in needs.items()}
