"""지난 시즌(2025-26) 1월 이적시장: 영입 팀과 비영입 팀의 마감 전후 성적 비교.

영입 명단은 FPL 현재 데이터의 team_join_date(2026-01-01 ~ 2026-02-05)로 찾는다.
지금도 그 팀에 남은 선수만 잡히므로 '현재까지 남은 1월 영입'이다.
"""
import json

import pandas as pd

from src.load import META, RAW, load_matches, load_team_map
from src.simulate import current_table

POS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}
DEADLINE = "2026-02-03"  # 마감(2026-02-02) 다음 날부터 '후반'


def _per_team(m: pd.DataFrame) -> pd.DataFrame:
    parts = []
    for side, gf, ga in (("home", "hg", "ag"), ("away", "ag", "hg")):
        pts = (m[gf] > m[ga]) * 3 + (m[gf] == m[ga]) * 1
        parts.append(pd.DataFrame({"team": m[side], "pts": pts, "gd": m[gf] - m[ga]}))
    d = pd.concat(parts).groupby("team").agg(n=("pts", "size"), pts=("pts", "sum"), gd=("gd", "sum"))
    return pd.DataFrame({"ppg": d.pts / d.n, "gdpg": d.gd / d.n})


def january_effect(season_path=RAW / "epl_matches_2025-26.csv",
                   bootstrap_path=RAW / "fpl_bootstrap-static_2026-12-10.json",
                   start="2026-01-01", end="2026-02-05", deadline=DEADLINE) -> dict:
    season = load_matches(season_path)
    cut = pd.Timestamp(deadline)
    pre, post = season[season.date < cut], season[season.date >= cut]
    a, b = _per_team(pre), _per_team(post)
    rk_pre, rk_fin = current_table(pre)["rank"], current_table(season)["rank"]

    team_map = load_team_map(META / "team_name_map.csv")
    boot = json.loads(open(bootstrap_path, encoding="utf-8").read())
    signings: dict[str, list] = {}
    for p in boot["elements"]:
        j = p.get("team_join_date")
        if j and start <= j <= end:
            team = team_map[p["team"]]
            signings.setdefault(team, []).append({"id": int(p["id"]), "name": p["web_name"], "pos": POS[p["element_type"]], "joined": j})

    teams = []
    for t in rk_fin.sort_values().index:
        s = sorted(signings.get(t, []), key=lambda x: x["joined"])
        teams.append({
            "team": t, "signings": s,
            "rank_deadline": int(rk_pre[t]), "rank_final": int(rk_fin[t]),
            "ppg_pre": round(float(a.ppg[t]), 2), "ppg_post": round(float(b.ppg[t]), 2),
            "d_ppg": round(float(b.ppg[t] - a.ppg[t]), 2),
        })
    signed = [t for t in teams if t["signings"]]
    unsigned = [t for t in teams if not t["signings"]]
    mean = lambda xs: round(sum(x["d_ppg"] for x in xs) / len(xs), 2) if xs else None
    return {
        "teams": teams,
        "summary": {
            "n_signed": len(signed), "n_unsigned": len(unsigned),
            "d_ppg_signed": mean(signed), "d_ppg_unsigned": mean(unsigned),
            "n_pre": int(len(pre)), "n_post": int(len(post)), "deadline": deadline,
        },
    }
