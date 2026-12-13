"""수비 기여 보정: 수비가 약한 팀은 공을 덜 갖고 더 많이 막아야 해서 90분당 수비 기여(태클·가로채기·걷어내기)가 부풀려진다.
팀 수비 부담 = 팀 경기당 기대실점(xGA) ÷ 리그 평균. 보정 수비 기여 = 90분당 수비 기여 ÷ 부담^K.
K=0.4는 2026-27 14라운드 데이터에서 팀 평균 수비 기여와 팀 xGA의 상관이 0에 가까워지는 값(0.50 → -0.02).
K=1(그대로 나누기)은 상관 -0.69로 과보정."""
import pandas as pd

K = 0.4


def team_def_load(matches: pd.DataFrame) -> pd.Series:
    h = pd.DataFrame({"team": matches["home"], "xga": matches["axg"]})
    a = pd.DataFrame({"team": matches["away"], "xga": matches["hxg"]})
    xga = pd.concat([h, a]).groupby("team")["xga"].mean()
    return xga / xga.mean()


def adjust_defcon(players: pd.DataFrame, matches: pd.DataFrame, k: float = K) -> pd.DataFrame:
    load = players["team"].map(team_def_load(matches)).fillna(1.0)
    return players.assign(defcon90_adj=players["defcon90"] / load ** k)
